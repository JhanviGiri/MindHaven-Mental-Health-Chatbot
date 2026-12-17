import pytest

from companion import create_app
from companion.security import limiter


@pytest.fixture()
def app(tmp_path):
    limiter._hits.clear()
    app = create_app({
        "TESTING": True, "SECRET_KEY": "test", "DATABASE_URL": f"sqlite:///{tmp_path/'t.db'}",
        "GEMINI_API_KEY": "", "AI_PROVIDER": "gemini", "AI_FALLBACK_PROVIDER": "", "SESSION_COOKIE_SECURE": False,
        "LOGIN_RATE_LIMIT": 100, "FALLBACK_MODEL_PATH": "",
    })
    yield app


class Client:
    def __init__(self, app):
        self.c = app.test_client()
        self.csrf = self.c.get("/api/auth/me").get_json()["csrf"]

    def _h(self):
        return {"X-CSRF-Token": self.csrf}

    def post(self, url, **json):
        r = self.c.post(url, json=json, headers=self._h())
        if r.is_json and "csrf" in (r.get_json() or {}):
            self.csrf = r.get_json()["csrf"]
        return r

    def get(self, url):
        return self.c.get(url)

    def delete(self, url):
        return self.c.delete(url, headers=self._h())


@pytest.fixture()
def client(app):
    return Client(app)


@pytest.fixture()
def user(client):
    r = client.post("/api/auth/register", username="alice", password="s3cretpass")
    assert r.status_code == 201
    return client
