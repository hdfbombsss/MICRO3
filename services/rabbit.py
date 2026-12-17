"""AMQP transport for the Compose deployment."""
import json
import logging
import time
from queue import Queue
from threading import Thread

import pika

EXCHANGE = "fridge.events"
BINDINGS = {
    "meal-plan.catalog": ["recipe.published.v1"],
    "shopping.events": [
        "pantry.stock.changed.v1",
        "meal-plan.confirmed.v1",
        "meal-plan.cancelled.v1",
    ],
}
CONSUMERS = {"meal-plan": "meal-plan.catalog", "shopping-list": "shopping.events"}


def connect():
    params = pika.ConnectionParameters(
        host="rabbitmq", credentials=pika.PlainCredentials("fridge", "local-fridge"),
        connection_attempts=5, retry_delay=2, blocked_connection_timeout=10,
    )
    return pika.BlockingConnection(params)


def declare(channel):
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
    for queue, topics in BINDINGS.items():
        channel.queue_declare(queue=queue, durable=True)
        for topic in topics:
            channel.queue_bind(exchange=EXCHANGE, queue=queue, routing_key=topic)


class Rabbit:
    def __init__(self):
        self.queue = Queue()
        self.routes = {}

    def start(self, role):
        with connect() as connection:
            declare(connection.channel())
        Thread(target=self.publish, daemon=True).start()
        if role in CONSUMERS:
            Thread(target=self.listen, args=(CONSUMERS[role],), daemon=True).start()

    def publish(self):
        while True:
            event = self.queue.get()
            while True:
                try:
                    with connect() as connection:
                        channel = connection.channel()
                        channel.confirm_delivery()
                        channel.basic_publish(
                            exchange=EXCHANGE, routing_key=event["eventType"],
                            body=json.dumps(event).encode(), mandatory=True,
                            properties=pika.BasicProperties(
                                delivery_mode=2, content_type="application/json",
                                message_id=event["eventId"],
                            ),
                        )
                    break
                except Exception:
                    logging.exception("Retrying publication")
                    time.sleep(1)
            self.queue.task_done()

    def receive(self, channel, method, properties, body):
        try:
            event = json.loads(body)
            self.routes[method.routing_key](event)
        except Exception:
            logging.exception("Failed to consume %s", method.routing_key)
            channel.basic_nack(method.delivery_tag, requeue=not method.redelivered)
            return
        channel.basic_ack(method.delivery_tag)
        logging.info("ACK %s %s", method.routing_key, event["correlationId"])

    def listen(self, queue):
        while True:
            try:
                with connect() as connection:
                    channel = connection.channel()
                    declare(channel)
                    channel.basic_qos(prefetch_count=1)
                    channel.basic_consume(queue=queue, on_message_callback=self.receive)
                    channel.start_consuming()
            except Exception:
                logging.exception("Reconnecting consumer")
                time.sleep(1)
