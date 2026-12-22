import time

import httpx
import pytest
from fastapi.testclient import TestClient

from agent import backend, main
from backend.main import app
from backend.tests.conftest import client, database

__all__ = ["client", "database"]


class FlakyBackend:
    """The test backend, with requests that fail or whose answers get lost."""

    def __init__(self):
        self.client = TestClient(app)
        self.lost: list[str] = []
        self.errors: list[tuple[str, int]] = []
        self.sent: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def request(self, method, path, json=None):
        name = f"{method} {path}"
        self.sent.append(name)
        for error in self.errors:
            ending, status = error
            if name.endswith(ending):
                self.errors.remove(error)
                return httpx.Response(status, request=httpx.Request(method, path))
        response = self.client.request(method, path, json=json)
        for ending in self.lost:
            if name.endswith(ending):
                self.lost.remove(ending)
                raise httpx.ReadTimeout("The answer was lost")
        return response


@pytest.fixture(autouse=True)
def flaky(monkeypatch):
    """Send the agent's requests to the test backend, and never really wait."""
    test_backend = FlakyBackend()
    monkeypatch.setattr(backend, "connect", lambda: test_backend)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    return test_backend


@pytest.fixture
def use_model(monkeypatch):
    """Give every agent the scripted model passed in."""

    def use(model):
        monkeypatch.setattr(main, "model", lambda: model)
        return model

    return use
