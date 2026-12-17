from flask import g

from .common import Error, Service, amounts, find, now, page, require, uid


class Shopping(Service):
    def __init__(self, system):
        super().__init__("shopping-list", system)
        self.rows = {}
        self.deleted = set()
        self.hints = {}
        self.created = {}
        for topic in [
            "meal-plan.confirmed.v1",
            "meal-plan.cancelled.v1",
            "pantry.stock.changed.v1",
        ]:
            system.broker.routes[topic] = self.receive

    def prepareShoppingContribution(self, b, planId):
        require(not self.system.fail, 503, "Учебный сбой подготовки покупок")
        require(planId not in self.deleted, 409, "Вклад отменён")
        amounts(b["items"])
        if planId in self.rows:
            row = self.rows[planId]
            require(all(row[k] == v for k, v in b.items()), 409, "Другой вклад")
            return row, 200
        self.created[planId] = now()
        self.rows[planId] = dict(b, planId=planId, status="DRAFT")
        self.logger.info(
            "cid=%s plan=%s contribution=DRAFT items=%s", g.cid, planId, len(b["items"])
        )
        return self.rows[planId], 201

    def getShoppingContribution(self, b, planId):
        return find(self.rows, planId), 200

    def cancelShoppingContribution(self, b, planId):
        self.deleted.add(planId)
        if planId in self.rows:
            self.rows[planId]["status"] = "CANCELLED"
        return None, 204

    def consume(self, e):
        p = e["payload"]
        if e["eventType"] == "pantry.stock.changed.v1":
            key = p["userId"], p["ingredientId"]
            if p["stockVersion"] > self.hints.get(key, (0,))[0]:
                self.hints[key] = (
                    p["stockVersion"],
                    p["availableQuantity"],
                    e["occurredAt"],
                )
        elif e["eventType"] == "meal-plan.cancelled.v1":
            self.cancelShoppingContribution(None, p["planId"])
        else:
            self.activate(p["planId"])
            if p["planId"] not in self.deleted:
                self.logger.info(
                    "cid=%s plan=%s contribution=ACTIVE",
                    e["correlationId"],
                    p["planId"],
                )

    def activate(self, k):
        if k not in self.deleted:
            self.rows[k]["status"] = "ACTIVE"

    def before(self):
        for k, r in self.rows.items():
            if r["status"] == "DRAFT" and self.created[k] < now(-30):
                try:
                    state = self.call("meal-plan", "GET", "meal-plans/" + k, uid())[
                        "status"
                    ]
                except Error:
                    continue
                if state == "CONFIRMED":
                    self.activate(k)
                if state in ("FAILED", "CANCELLED"):
                    self.cancelShoppingContribution(None, k)

    def getShoppingList(self, b):
        result = {}
        for k, r in self.rows.items():
            if r["userId"] != g.user or r["status"] != "ACTIVE":
                continue
            for x in r["items"]:
                i = x["ingredientId"]
                _, hint, date = self.hints.get((g.user, i), (0, 0, None))
                row = result.setdefault(
                    (i, x["unit"]),
                    dict(
                        ingredientId=i,
                        name=x["name"],
                        unit=x["unit"],
                        requiredQuantity=0,
                        relatedPlanIds=[],
                        availableQuantityHint=hint,
                        stockObservedAt=date,
                    ),
                )
                row["requiredQuantity"] = round(
                    row["requiredQuantity"] + x["quantity"], 3
                )
                row["relatedPlanIds"].append(k)
        return page(list(result.values())), 200
