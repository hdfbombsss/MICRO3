import json
import logging
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from http import HTTPStatus
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

import requests
import yaml
from flask import Flask, g, jsonify, request
from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from werkzeug.exceptions import HTTPException

from mocks.local import USERS


def uid():
    return str(uuid4())


def now(seconds=0):
    return (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat()


class Error(Exception):
    def __init__(self, status, detail):
        self.status = status
        super().__init__(detail)


class UpstreamError(Error):
    """Keep the upstream HTTP response distinct from a local transport error."""

    def __init__(self, service, attempts, http_status, detail):
        super().__init__(
            http_status if http_status and http_status < 500 else 503, detail
        )
        self.service = service
        self.attempts = attempts
        self.http_status = http_status


def require(condition, status=422, msg="Некорректные данные"):
    if not condition:
        raise Error(status, msg)


def find(table, key):
    require(key in table, 404, "Ресурс не найден")
    return table[key]


def page(items):
    p, s = int(request.args.get("page", 1)), int(request.args.get("size", 20))
    return dict(
        items=items[(p - 1) * s : p * s],
        pagination=dict(
            page=p, size=s, totalItems=len(items), totalPages=(len(items) + s - 1) // s
        ),
    )


def amounts(items):
    seen = set()
    for x in items:
        k = x["ingredientId"]
        require(k not in seen, 422, "Повтор ингредиента")
        seen.add(k)
        n = Decimal(str(x["quantity"]))
        digits = 0 if x["unit"] == "pcs" else 3
        require(
            n.is_finite()
            and 0 < n <= 10**10
            and n.normalize().as_tuple().exponent >= -digits,
            422,
            "Неверная точность или количество",
        )
    return items


def scale(recipe, portions):
    result = []
    for item in recipe["ingredients"]:
        factor = 1 if item["unit"] == "pcs" else 1000
        units = round(item["quantity"] * factor) * portions
        base = recipe["baseServings"]
        result.append(dict(item, quantity=((units + base - 1) // base) / factor))
    return result


def split(items, available):
    reserved, missing = [], []
    for x in items:
        take = min(available.get(x["ingredientId"], 0), x["quantity"])
        if take:
            reserved.append(dict(x, quantity=take))
        if take < x["quantity"]:
            missing.append(dict(x, quantity=round(x["quantity"] - take, 3)))
    return reserved, missing


def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("pika").setLevel(logging.WARNING)


def application(name):
    logger = logging.getLogger("fridge." + name)
    app = Flask(name)
    app.json.ensure_ascii = False

    @app.before_request
    def trace():
        g.started = time.monotonic()
        g.cid = uid()
        if "X-Correlation-Id" in request.headers:
            g.cid = str(UUID(request.headers["X-Correlation-Id"]))

    @app.after_request
    def finish(response):
        response.headers["X-Correlation-Id"] = g.cid
        if request.path != "/health":
            status = response.status_code
            level = (
                logging.ERROR
                if status >= 500
                else logging.WARNING
                if status >= 400
                else logging.INFO
            )
            logger.log(
                level,
                "cid=%s %s %s status=%s ms=%.1f",
                g.cid,
                request.method,
                request.url_rule or "<unmatched>",
                status,
                (time.monotonic() - g.started) * 1000,
            )
        return response

    @app.errorhandler(Exception)
    def problem(e):
        if isinstance(e, Error):
            status = e.status
        elif isinstance(e, HTTPException):
            status = e.code
        elif isinstance(e, (ValueError, ValidationError)):
            status = 400
        else:
            logger.exception("cid=%s internal error", g.cid)
            status = 500
        title = HTTPStatus(status).phrase
        detail = e.message if isinstance(e, ValidationError) else str(e)
        return (
            jsonify(
                type="about:blank",
                status=status,
                title=title,
                detail=detail if status < 500 or isinstance(e, Error) else title,
                instance=request.path,
                code=HTTPStatus(status).name,
                correlationId=g.cid,
            ),
            status,
            {"Content-Type": "application/problem+json"},
        )

    return app


def validate(schema, data, doc):
    Draft202012Validator(
        dict(schema, components=doc["components"]), format_checker=FormatChecker()
    ).validate(data)


class Service:
    def __init__(self, name, system):
        self.app = application(name)
        self.logger = logging.getLogger("fridge." + name)
        self.system = system
        self.lock = RLock()
        self.cache = {}
        self.inbox = set()
        self.doc = yaml.safe_load(
            (
                Path(__file__).resolve().parents[1] / "api" / f"{name}-service.yaml"
            ).read_text(encoding="utf8")
        )
        for path, methods in self.doc["paths"].items():
            for method, op in methods.items():
                route = path.replace("{", "<").replace("}", ">")
                self.app.add_url_rule(
                    route,
                    op["operationId"],
                    lambda op=op, **args: self.handle(op, args),
                    methods=[method.upper()],
                )
                if path.startswith("/api/"):
                    system.public[route] = name

    def handle(self, op, args):
        token = request.headers.get("Authorization", "")
        require(token.startswith("Bearer "), 401, "Нужен Bearer token")
        token = token[7:]
        if request.path.startswith("/internal/"):
            require(token == self.system.secret, 403, "Только для сервисов")
            g.user = "internal"
        else:
            require(token in USERS, 401, "Неизвестный токен")
            g.user = USERS[token]
            if op["operationId"] in ("publishRecipe", "replaceRecipe"):
                require(token == "admin", 403, "Нужна роль recipe-admin")
        key = None
        for param in op.get("parameters", []):
            name = param["name"]
            v = {"header": request.headers, "path": args, "query": request.args}[
                param["in"]
            ].get(name)
            if v is None:
                require(not param.get("required"), 400, "Не указан " + name)
                continue
            schema = param["schema"]
            if schema.get("type") == "integer":
                v = int(v)
            validate(schema, v, self.doc)
            if name == "Idempotency-Key":
                key = (g.user, request.method, request.path, v)
        body = None
        if "requestBody" in op:
            body = request.get_json()
            validate(
                op["requestBody"]["content"]["application/json"]["schema"],
                body,
                self.doc,
            )
        signature = json.dumps([body, request.headers.get("If-Match")], sort_keys=True)
        with self.lock:
            self.before()
            if key and key in self.cache:
                expiry, old, response = self.cache[key]
                if expiry > time.time():
                    require(
                        old == signature,
                        409,
                        "Ключ уже использован для другого запроса",
                    )
                    self.logger.info(
                        "cid=%s replay operation=%s", g.cid, op["operationId"]
                    )
                    return response
            data, status, *headers = getattr(self, op["operationId"])(body, **args)
            if status != 204:
                validate(
                    op["responses"][str(status)]["content"]["application/json"][
                        "schema"
                    ],
                    data,
                    self.doc,
                )
            response = (
                ("", 204)
                if status == 204
                else (
                    self.app.json.dumps(data),
                    status,
                    {
                        "Content-Type": "application/json",
                        **(headers[0] if headers else {}),
                    },
                )
            )
            if key:
                self.cache[key] = (time.time() + 604800, signature, response)
            return response

    def before(self):
        pass

    def emit(self, schema, topic, identifier, version, payload, cid):
        event = dict(
            eventId=uid(),
            eventType=topic,
            occurredAt=now(),
            schemaVersion=1,
            correlationId=cid,
            aggregateId=identifier,
            aggregateVersion=version,
            payload=payload,
        )
        validate(self.doc["components"]["schemas"][schema], event, self.doc)
        self.logger.info(
            "cid=%s enqueue topic=%s event=%s", cid, topic, event["eventId"]
        )
        self.system.broker.queue.put(event)

    def receive(self, event):
        with self.lock:
            if event["eventId"] not in self.inbox:
                self.consume(event)
                self.inbox.add(event["eventId"])
                self.logger.info(
                    "cid=%s consumed topic=%s event=%s",
                    event.get("correlationId", "-"),
                    event["eventType"],
                    event["eventId"],
                )

    def call(self, name, method, path, cid, body=None, key=None):
        headers = {
            "Authorization": "Bearer " + self.system.secret,
            "X-Correlation-Id": cid,
        }
        if key:
            headers["Idempotency-Key"] = key
        for attempt in range(3):
            http_status = None
            try:
                r = requests.request(
                    method,
                    self.system.urls[name] + "/internal/v1/" + path,
                    json=body,
                    headers=headers,
                    timeout=2,
                )
                self.logger.log(
                    logging.INFO if r.ok else logging.WARNING,
                    "cid=%s target=%s method=%s attempt=%s status=%s",
                    cid,
                    name,
                    method,
                    attempt + 1,
                    r.status_code,
                )
                http_status = r.status_code
                if r.ok:
                    return r.json() if r.content else None
                if r.status_code < 500:
                    raise UpstreamError(
                        name, attempt + 1, http_status, r.json()["detail"]
                    )
            except requests.RequestException:
                self.logger.warning(
                    "cid=%s target=%s attempt=%s connection failed",
                    cid,
                    name,
                    attempt + 1,
                )
            time.sleep(0.05 * (attempt + 1))
        raise UpstreamError(name, attempt + 1, http_status, name + " недоступен")
