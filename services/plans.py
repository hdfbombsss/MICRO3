import time
from threading import Thread

from flask import g

from .common import Error, Service, UpstreamError, find, now, page, require, scale, uid


class Plans(Service):
    def __init__(self, system):
        super().__init__("meal-plan", system)
        self.plans = {}
        self.snapshots = {}
        self.titles = {}
        self.reasons = {}
        system.broker.routes["recipe.published.v1"] = self.receive

    def consume(self, e):
        k = e["aggregateId"]
        if e["aggregateVersion"] > self.titles.get(k, (0,))[0]:
            self.titles[k] = (e["aggregateVersion"], e["payload"]["title"])

    def listMealPlans(self, b):
        return page(
            sorted(
                [p for p in self.plans.values() if p["userId"] == g.user],
                key=lambda p: p["createdAt"],
                reverse=True,
            )
        ), 200

    def getMealPlanDecision(self, b, planId):
        return find(self.plans, planId), 200

    def getMealPlan(self, b, planId):
        p = find(self.plans, planId)
        require(p["userId"] == g.user, 404, "Ресурс не найден")
        return p, 200

    def createMealPlan(self, b):
        k = uid()
        p = dict(
            b,
            id=k,
            userId=g.user,
            recipeTitle=None,
            status="PENDING",
            failure=None,
            version=1,
            createdAt=now(),
            updatedAt=now(),
        )
        self.plans[k] = p
        self.logger.info("cid=%s plan=%s state=PENDING", g.cid, k)
        Thread(target=self.run, args=(p, g.cid), daemon=True).start()
        return p, 202, {"Location": "/api/v1/meal-plans/" + k}

    def cancelMealPlan(self, b, planId):
        p, _ = self.getMealPlan(b, planId)
        require(p["status"] != "FAILED", 409, "План уже отклонён")
        if p["status"] not in ("COMPENSATING", "CANCELLED"):
            finished = p["status"] == "CONFIRMED"
            self.reasons[planId] = b["reason"]
            self.transition(p, g.cid, "COMPENSATING")
            if finished:
                Thread(target=self.cleanup, args=(p, g.cid, None), daemon=True).start()
        return p, 202

    def transition(self, p, cid, state, **changes):
        p.update(status=state, version=p["version"] + 1, updatedAt=now(), **changes)
        self.logger.info("cid=%s plan=%s state=%s", cid, p["id"], state)

    def run(self, p, cid):
        k = p["id"]
        deadline = time.monotonic() + 60

        def check():
            require(p["status"] != "COMPENSATING", 409, "Отмена")
            require(time.monotonic() < deadline, 503, "Истёк срок выполнения")

        def step(name, method, path, body, lookup, expected):
            try:
                return self.call(name, method, path, cid, body, uid())
            except Error as e:
                if e.status != 503:
                    raise
                try:
                    record = self.call(name, "GET", lookup, cid)
                except Error:
                    raise e
                if record["status"] != expected:
                    raise e
                return record

        try:
            with self.lock:
                check()
            recipe = self.call(
                "recipe",
                "GET",
                f"recipes/{p['recipeId']}/versions/{p['recipeVersion']}",
                cid,
            )
            with self.lock:
                check()
                self.snapshots[k] = recipe
            reserve = "pantry-reservations/" + k
            shopping = "shopping-contributions/" + k
            held = step(
                "pantry",
                "POST",
                "pantry-reservations",
                dict(
                    planId=k,
                    userId=p["userId"],
                    requiredIngredients=scale(recipe, p["portions"]),
                ),
                reserve,
                "HELD",
            )
            with self.lock:
                check()
                self.transition(p, cid, "RESERVED", recipeTitle=recipe["title"])
            step(
                "shopping-list",
                "PUT",
                shopping,
                dict(userId=p["userId"], items=held["missing"]),
                shopping,
                "DRAFT",
            )
            with self.lock:
                check()
                self.transition(p, cid, "LIST_PREPARED")
            step(
                "pantry", "POST", reserve + "/confirmation", None, reserve, "ALLOCATED"
            )
            with self.lock:
                check()
                self.transition(p, cid, "CONFIRMED")
                self.emit(
                    "MealPlanConfirmedEvent",
                    "meal-plan.confirmed.v1",
                    k,
                    p["version"],
                    dict(planId=k, userId=p["userId"]),
                    cid,
                )
        except Exception as e:
            if not isinstance(e, Error):
                self.logger.exception("cid=%s plan=%s saga failed", cid, k)
            with self.lock:
                if p["status"] == "CONFIRMED":
                    return
                failure = (
                    None
                    if k in self.reasons
                    else dict(code="SAGA_FAILED", detail=str(e))
                )
                if failure and isinstance(e, UpstreamError):
                    failure.update(
                        service=e.service, attempts=e.attempts, httpStatus=e.http_status
                    )
                if p["status"] != "COMPENSATING":
                    self.transition(p, cid, "COMPENSATING")
            self.cleanup(p, cid, failure)

    def cleanup(self, p, cid, failure):
        k = p["id"]
        pending = {
            "shopping-list": ("shopping-contributions/", uid()),
            "pantry": ("pantry-reservations/", uid()),
        }
        while pending:
            for name, (path, key) in list(pending.items()):
                try:
                    self.call(name, "DELETE", path + k, cid, key=key)
                except Error as err:
                    self.logger.warning(
                        "cid=%s plan=%s cleanup pending target=%s status=%s",
                        cid,
                        k,
                        name,
                        err.status,
                    )
                else:
                    del pending[name]
            if pending:
                time.sleep(1)
        with self.lock:
            if failure:
                failure["compensation"] = "COMPLETED"
            self.transition(
                p, cid, "FAILED" if failure else "CANCELLED", failure=failure
            )
            if not failure:
                self.emit(
                    "MealPlanCancelledEvent",
                    "meal-plan.cancelled.v1",
                    k,
                    p["version"],
                    dict(planId=k, userId=p["userId"], reason=self.reasons[k]),
                    cid,
                )
