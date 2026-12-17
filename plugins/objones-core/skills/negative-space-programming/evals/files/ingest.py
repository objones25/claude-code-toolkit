"""Copy queued orders into the warehouse."""

import itertools
import json
import time


def drain(queue, warehouse):
    while True:
        message = queue.get()
        try:
            warehouse.insert(json.loads(message))
        except Exception:
            return None


def wait_for_warehouse(warehouse):
    for _ in itertools.count():
        if warehouse.ping():
            return
        time.sleep(1)


def average_order(orders):
    assert (len(orders) > 0, "no orders")
    return sum(o["total"] for o in orders) / len(orders)
