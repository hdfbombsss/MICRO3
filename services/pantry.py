from flask import g

from .common import Service, amounts, find, now, page, require, split, uid


class Pantry(Service):
    def __init__(self, system):
        super().__init__("pantry", system)
        self.stock = {}
        self.ids = {}
        self.reservations = {}
        self.deleted = set()
        self.receipts = {}

    def change(self, user, x, field, sign=1):
        key = user, x["ingredientId"]
        row = self.stock.setdefault(
            key,
            dict(
                ingredientId=key[1],
                name=x["name"],
                unit=x["unit"],
                onHandQuantity=0,
                reservedQuantity=0,
                version=0,
            ),
        )
        row[field] = round(row[field] + sign * x["quantity"], 3)
        row["availableQuantity"] = round(
            row["onHandQuantity"] - row["reservedQuantity"], 3
        )
        row["version"] += 1
        payload = dict(row, userId=user)
        payload["stockVersion"] = payload.pop("version")
        self.emit(
            "PantryStockChangedEvent",
            "pantry.stock.changed.v1",
            self.ids.setdefault(key, uid()),
            row["version"],
            payload,
            g.cid,
        )

    def before(self):
        for r in self.reservations.values():
            if r["status"] == "HELD" and r["expiresAt"] <= now():
                self.release(r, "EXPIRED")

    def getPantry(self, b):
        return page([x for (u, _), x in self.stock.items() if u == g.user]), 200

    def receiveIngredients(self, b):
        items = self.call("recipe", "POST", "ingredient-checks", g.cid, b)["items"]
        for x in items:
            self.change(g.user, x, "onHandQuantity")
        receipt = dict(id=uid(), userId=g.user, items=items, createdAt=now())
        self.receipts[receipt["id"]] = receipt
        return receipt, 201

    def reserveIngredients(self, b):
        k, u = b["planId"], b["userId"]
        require(
            k not in self.deleted and k not in self.reservations,
            409,
            "Резерв уже обработан",
        )
        available = {
            i: x["availableQuantity"]
            for (owner, i), x in self.stock.items()
            if u == owner
        }
        held, missing = split(amounts(b["requiredIngredients"]), available)
        for x in held:
            self.change(u, x, "reservedQuantity")
        r = dict(
            planId=k,
            userId=u,
            status="HELD",
            version=1,
            expiresAt=now(300),
            reserved=held,
            missing=missing,
        )
        self.reservations[k] = r
        self.logger.info(
            "cid=%s plan=%s reservation=HELD held_items=%s missing_items=%s",
            g.cid,
            k,
            len(held),
            len(missing),
        )
        return r, 201

    def getReservation(self, b, planId):
        return find(self.reservations, planId), 200

    def allocateReservation(self, b, planId):
        r = find(self.reservations, planId)
        require(r["status"] != "EXPIRED", 410, "Истёк срок резерва")
        require(r["status"] != "RELEASED", 409, "Резерв снят")
        if r["status"] == "HELD":
            self.logger.info("cid=%s plan=%s reservation=ALLOCATED", g.cid, planId)
            r.update(status="ALLOCATED", expiresAt=None, version=r["version"] + 1)
        return r, 200

    def release(self, r, status):
        if r["status"] in ("HELD", "ALLOCATED"):
            for x in r["reserved"]:
                self.change(r["userId"], x, "reservedQuantity", -1)
            self.logger.info(
                "cid=%s plan=%s reservation=%s", g.cid, r["planId"], status
            )
            r.update(status=status, expiresAt=None, version=r["version"] + 1)

    def releaseReservation(self, b, planId):
        self.deleted.add(planId)
        if planId in self.reservations:
            self.release(self.reservations[planId], "RELEASED")
        return None, 204
