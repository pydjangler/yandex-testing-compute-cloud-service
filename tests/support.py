import os

import requests


class StubControl:
    def __init__(self):
        self.url = os.environ["STUB_URL"]

    def reset(self, **settings):
        response = requests.post(self.url + "/control/reset", json=settings, timeout=5)
        response.raise_for_status()

    def state(self):
        response = requests.get(self.url + "/control/state", timeout=5)
        response.raise_for_status()
        return response.json()

    def events(self, name):
        return [event for event in self.state()["events"] if event["name"] == name]
