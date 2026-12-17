import argparse
from threading import Event, Thread

import requests
from flask import Response, g, request
from werkzeug.serving import make_server

from mocks.local import Broker
from services.common import configure_logging, Error, application, uid
from services.pantry import Pantry
from services.plans import Plans
from services.recipe import Recipe
from services.shopping import Shopping


class System:
    def __init__(self, fail=False):
        self.fail = fail
        self.secret = uid()
        self.broker = Broker()
        self.public = {}
        self.urls = {}
        self.servers = []
        self.services = {}
        for cls in [Recipe, Pantry, Shopping, Plans]:
            service = cls(self)
            name = service.app.name
            self.services[name] = service
            self.serve(name, service.app, 0)
        self.broker.start()
        self.gateway = application("gateway")
        for path, name in self.public.items():
            methods = [
                method
                for rule in self.services[name].app.url_map.iter_rules()
                if rule.rule == path
                for method in rule.methods - {"OPTIONS", "HEAD"}
            ]
            self.gateway.add_url_rule(
                path,
                path,
                lambda name=name, **kwargs: self.proxy(name),
                methods=methods,
            )

    def serve(self, name, app, port):
        server = make_server("127.0.0.1", port, app, threaded=True)
        self.servers.append(server)
        self.urls[name] = f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever, daemon=True).start()
        return self.urls[name]

    def proxy(self, name):
        headers = {
            h: request.headers[h]
            for h in ["Authorization", "Content-Type", "Idempotency-Key", "If-Match"]
            if h in request.headers
        }
        headers["X-Correlation-Id"] = g.cid
        try:
            r = requests.request(
                request.method,
                self.urls[name] + request.path,
                params=request.args.to_dict(flat=False),
                headers=headers,
                data=request.get_data(),
                timeout=9,
                allow_redirects=False,
            )
        except requests.RequestException:
            raise Error(503, "Сервис недоступен")
        return Response(
            r.content,
            r.status_code,
            {
                h: r.headers[h]
                for h in ["Location", "ETag", "Content-Type"]
                if h in r.headers
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-shopping", action="store_true")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    configure_logging()
    system = System(args.fail_shopping)
    print("FRIDGE", system.serve("gateway", system.gateway, args.port), flush=True)
    try:
        Event().wait()
    except KeyboardInterrupt:
        pass
