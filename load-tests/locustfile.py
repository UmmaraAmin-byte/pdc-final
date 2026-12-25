"""Load test for the shop: the number of customers grows in steps."""
import os

from locust import HttpUser, LoadTestShape, constant_pacing, task

# "users:seconds" for each step
STEPS = os.getenv("STEPS", "5:60 15:90 30:150")


class Customer(HttpUser):
    wait_time = constant_pacing(1)  # each customer opens the page once a second

    @task
    def browse_shop(self):
        # A new connection each time, so new pods get a fair share of the traffic
        self.client.get("/", headers={"Connection": "close"})


class StepLoad(LoadTestShape):
    steps = [tuple(int(n) for n in step.split(":")) for step in STEPS.split()]

    def tick(self):
        elapsed = self.get_run_time()
        for users, seconds in self.steps:
            if elapsed < seconds:
                return users, 5
            elapsed -= seconds
        return None
