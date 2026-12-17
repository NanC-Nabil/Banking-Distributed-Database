from locust import HttpUser, task, constant

class DuplicateTransferUser(HttpUser):
    wait_time = constant(0.2)

    @task
    def duplicate_transfer(self):
        self.client.post(
            "/transfers",
            json={
                "from_account": "LOAD_SOURCE",
                "to_account": "LOAD_DEST",
                "amount": "10.00",
                "idempotency_key": "660e8400-e29b-41d4-a716-446655440099",
                "description": "Idempotency concurrency test"
            },
            name="/transfers (same key)"
        )