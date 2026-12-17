
from locust import HttpUser, task, between
from uuid import uuid4


class BankingTransferUser(HttpUser):
    wait_time = between(1, 2)

    @task
    def make_transfer(self):
        self.client.post(
            "/transfers",
            json={
                "from_account": "LOAD_SOURCE",
                "to_account": "LOAD_DEST",
                "amount": "10.00",
                "idempotency_key": str(uuid4()),
                "description": "Concurrent load test"
            },
            name="/transfers"
        )
