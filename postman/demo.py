"""Исполняемая коллекция. Запускать на чистом стенде."""

import argparse
import time
import uuid
from datetime import date

import requests


def call(base, method, path, body=None, key=None, token="demo", expected=200, **extra):
    headers = {"Authorization": "Bearer " + token, **extra}
    if method != "GET":
        headers["Idempotency-Key"] = key or str(uuid.uuid4())
    r = requests.request(method, base + path, json=body, headers=headers, timeout=12)
    if r.status_code != expected:
        raise AssertionError((path, r.status_code, r.text))
    return r.json()


def wait_for(read, condition):
    end = time.monotonic() + 12
    while True:
        result = read()
        if condition(result):
            return result
        if time.monotonic() > end:
            raise AssertionError(result)
        time.sleep(0.05)


def demonstrate(base, fail=False):
    def get(path):
        return call(base, "GET", "/api/v1/" + path)

    recipe = get("recipes/11111111-1111-4111-8111-111111111111")
    print("Рецепт:", recipe["title"])
    items = recipe["ingredients"][:2]
    key = str(uuid.uuid4())

    def receive():
        return call(
            base,
            "POST",
            "/api/v1/pantry-receipts",
            dict(items=items),
            key,
            expected=201,
        )

    receipt = receive()
    assert receive() == receipt
    assert [x["onHandQuantity"] for x in get("pantry")["items"]] == [2, 1]
    print("Повтор поступления не изменил запасы")
    body = dict(
        recipeId=recipe["id"],
        recipeVersion=1,
        portions=2,
        plannedFor=date.today().isoformat(),
    )
    key = str(uuid.uuid4())

    def create():
        return call(base, "POST", "/api/v1/meal-plans", body, key, expected=202)

    plan = create()
    assert create() == plan
    path = "meal-plans/" + plan["id"]

    def final(state):
        p = wait_for(
            lambda: get(path),
            lambda x: (
                x["status"] in ["CONFIRMED", "FAILED", "CANCELLED"]
                if state != "CANCELLED"
                else x["status"] == "CANCELLED"
            ),
        )
        print(p["status"], p["failure"] or "")
        assert p["status"] == state
        return p

    if fail:
        p = final("FAILED")
        failure = p["failure"]
        assert failure["service"] == "shopping-list"
        assert failure["httpStatus"] == 503
        assert failure["attempts"] == 3
        assert failure["compensation"] == "COMPLETED"
    else:
        final("CONFIRMED")
        rows = wait_for(lambda: get("shopping-list")["items"], bool)
        assert (
            len(rows) == 1
            and rows[0]["name"] == "Лук"
            and rows[0]["requiredQuantity"] == 1
        )
        assert [x["availableQuantity"] for x in get("pantry")["items"]] == [0, 0]
        print("В покупках только лук, 1 шт.")
        call(
            base,
            "POST",
            "/api/v1/" + path + "/cancellation",
            dict(reason="Проверка отмены"),
            expected=202,
        )
        final("CANCELLED")
    assert get("shopping-list")["items"] == []
    assert [x["availableQuantity"] for x in get("pantry")["items"]] == [2, 1]
    print("Покупки пусты. Доступны 2 картофелины и 1 морковь.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    demonstrate(args.url, args.failure)
