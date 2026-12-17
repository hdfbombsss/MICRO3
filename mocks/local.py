"""Учебные токены вместо Keycloak и асинхронный транспорт вместо RabbitMQ."""

import logging
from queue import Queue
from threading import Thread

USERS = {
    "demo": "22222222-2222-4222-8222-222222222222",
    "other": "33333333-3333-4333-8333-333333333333",
    "admin": "55555555-5555-4555-8555-555555555555",
}


class Broker:
    def __init__(self):
        self.queue = Queue()
        self.routes = {}
        self.dead_letters = []

    def start(self):
        Thread(target=self.consume, daemon=True).start()

    def consume(self):
        while True:
            event = self.queue.get()
            for attempt in range(3):
                try:
                    self.routes[event["eventType"]](event)
                    logging.info(
                        "ACK %s %s", event["eventType"], event["correlationId"]
                    )
                    break
                except Exception:
                    logging.exception("Delivery failed")
            else:
                self.dead_letters.append(event)
            self.queue.task_done()
