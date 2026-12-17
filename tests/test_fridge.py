import logging
import unittest
from datetime import date

from postman.demo import call, demonstrate, wait_for
from run import System
from services.common import Error, amounts, scale, split, uid


class Rules(unittest.TestCase):
    def test_rounding(self):
        r = dict(
            baseServings=3,
            ingredients=[dict(unit="pcs", quantity=1), dict(unit="ml", quantity=1)],
        )
        self.assertEqual([x["quantity"] for x in scale(r, 1)], [1, 0.334])

    def test_partial(self):
        held, missing = split([dict(ingredientId="a", quantity=5)], {"a": 2})
        self.assertEqual((held[0]["quantity"], missing[0]["quantity"]), (2, 3))

    def test_precision(self):
        with self.assertRaises(Error):
            amounts([dict(ingredientId="a", unit="pcs", quantity=0.5)])


class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        cls.system = System()
        cls.base = cls.system.serve("gateway", cls.system.gateway, 0)

    def test_success(self):
        demonstrate(self.base)

    def test_failure(self):
        s = System(True)
        demonstrate(s.serve("gateway", s.gateway, 0), True)

    def test_gateway(self):
        for path, token, status in [
            ("/internal/v1/ingredient-checks", "demo", 404),
            ("/api/v1/pantry", "invalid", 401),
            ("/api/v1/recipes?size=101", "demo", 400),
        ]:
            p = call(self.base, "GET", path, token=token, expected=status)
            self.assertEqual(p["status"], status)
            self.assertIn("correlationId", p)

    def test_catalog(self):
        path = "/api/v1/recipes"
        r = call(self.base, "GET", path)["items"][0]
        b = {k: r[k] for k in ["ingredients", "title", "steps", "baseServings"]}
        key = uid()
        call(self.base, "POST", path, b, expected=403)
        new = call(self.base, "POST", path, b, key, "admin", 201)
        b["title"] = "Суп"
        call(self.base, "POST", path, b, key, "admin", 409)
        updated = call(
            self.base,
            "PUT",
            path + "/" + new["id"],
            b,
            token="admin",
            **{"If-Match": '"1"'},
        )
        self.assertEqual(updated["version"], 2)
        self.system.broker.queue.join()
        self.assertEqual(
            self.system.services["meal-plan"].titles[new["id"]], (2, "Суп")
        )
        result = call(
            self.base,
            "POST",
            "/api/v1/recipe-matches",
            dict(availableIngredients=b["ingredients"], portions=2),
        )
        self.assertEqual(result["items"][0]["missingIngredients"], [])

    def test_aggregation(self):
        path = "/api/v1/meal-plans"
        b = dict(
            recipeId="11111111-1111-4111-8111-111111111111",
            recipeVersion=1,
            portions=2,
            plannedFor=date.today().isoformat(),
        )

        def get(p):
            return call(self.base, "GET", p, token="other")

        ids = [
            call(self.base, "POST", path, b, token="other", expected=202)["id"]
            for _ in range(2)
        ]
        for k in ids:
            wait_for(lambda: get(path + "/" + k), lambda p: p["status"] == "CONFIRMED")
        self.system.broker.queue.join()

        def rows():
            return get("/api/v1/shopping-list")["items"]

        self.assertEqual(sum(x["requiredQuantity"] for x in rows()), 8)
        call(self.base, "GET", path + "/" + ids[0], expected=404)
        call(
            self.base,
            "POST",
            path + "/" + ids[0] + "/cancellation",
            dict(reason="Отмена"),
            token="other",
            expected=202,
        )
        wait_for(lambda: get(path + "/" + ids[0]), lambda p: p["status"] == "CANCELLED")
        self.assertEqual(sum(x["requiredQuantity"] for x in rows()), 4)
        self.assertTrue(all(x["relatedPlanIds"] == ids[1:] for x in rows()))

    def test_expired_hold(self):
        from unittest.mock import patch

        pantry = self.system.services["pantry"]
        base = self.system.urls["pantry"]
        k = uid()
        path = "/internal/v1/pantry-reservations"
        token = self.system.secret
        item = call(self.base, "GET", "/api/v1/recipes")["items"][0]["ingredients"][0]
        body = dict(planId=k, userId=uid(), requiredIngredients=[item])
        call(base, "POST", path, body, token=token, expected=201)
        with patch("services.pantry.now", return_value="2099-01-01T00:00:00+00:00"):
            call(
                base,
                "POST",
                path + "/" + k + "/confirmation",
                token=token,
                expected=410,
            )
        self.assertEqual(pantry.reservations[k]["status"], "EXPIRED")

    def test_late_event(self):
        shop = self.system.services["shopping-list"]
        k = uid()
        base = self.system.urls["shopping-list"]
        path = "/internal/v1/shopping-contributions/" + k
        body = dict(userId=uid(), items=[])
        call(base, "PUT", path, body, token=self.system.secret, expected=201)
        shop.cancelShoppingContribution(None, k)
        event = dict(
            eventId=uid(), eventType="meal-plan.confirmed.v1", payload=dict(planId=k)
        )
        shop.receive(event)
        shop.receive(event)
        self.assertEqual(shop.rows[k]["status"], "CANCELLED")
        call(base, "PUT", path, body, token=self.system.secret, expected=409)
