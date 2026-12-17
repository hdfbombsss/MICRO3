"""One HTTP application per container. Only the gateway publishes a host port."""
import os
from pathlib import Path

import yaml
from werkzeug.serving import run_simple

from run import System, Pantry, Recipe, Plans, Shopping
from services.common import configure_logging, application
from services.rabbit import Rabbit

APPS = {"recipe": Recipe, "pantry": Pantry, "meal-plan": Plans, "shopping-list": Shopping}


class Cluster:
    def __init__(self):
        self.urls = {name: f"http://{name}:8080" for name in APPS}
        self.secret = os.getenv("SERVICE_TOKEN", "fridge-local-internal")
        self.fail = os.getenv("FAIL_SHOPPING") == "1"
        self.public = {}
        self.broker = Rabbit()

    def gateway(self):
        app = application("gateway")
        for name in APPS:
            spec = Path("api", name + "-service.yaml")
            for path, methods in yaml.safe_load(spec.read_text(encoding="utf8"))["paths"].items():
                if path.startswith("/api/"):
                    route = path.replace("{", "<").replace("}", ">")
                    app.add_url_rule(
                        route, path, lambda name=name, **kw: System.proxy(self, name),
                        methods=[method.upper() for method in methods],
                    )
        return app


if __name__ == "__main__":
    configure_logging()
    role = os.environ["ROLE"]
    cluster = Cluster()
    if role == "gateway":
        app = cluster.gateway()
    else:
        service = APPS[role](cluster)
        app = service.app
        cluster.broker.start(role)

    @app.get("/health")
    def health():
        return {"service": role, "status": "ok"}

    run_simple("0.0.0.0", 8080, app, threaded=True)
