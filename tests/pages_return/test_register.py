import pytest
import requests

from app.models.user import User
from app.procedures.pages_return import register as register_module


def test_register_page_get_renders_form(client):
    response = client.get("/register")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "register" in html.lower() or "password" in html.lower()


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "", "password": "secret"},
        {"username": "kirill", "password": ""},
        {"username": "   ", "password": "secret"},
        {},
    ],
)
def test_register_missing_fields_does_not_create_user(client, db_session, monkeypatch, payload):
    called = False

    def fake_exists(username):
        nonlocal called
        called = True
        return True, username

    monkeypatch.setattr(register_module, "_github_user_exists", fake_exists)
    before_count = db_session.query(User).count()

    response = client.post("/register", data=payload, follow_redirects=True)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert called is False
    assert "Укажите имя пользователя GitHub и пароль" in html
    assert db_session.query(User).count() == before_count


def test_register_duplicate_username_case_insensitive(client, create_user, db_session, monkeypatch):
    create_user(username="KirillZavadski", password="old_password")

    called = False

    def fake_exists(username):
        nonlocal called
        called = True
        return True, username

    monkeypatch.setattr(register_module, "_github_user_exists", fake_exists)
    before_count = db_session.query(User).count()

    response = client.post(
        "/register",
        data={"username": "kirillzavadski", "password": "new_password"},
        follow_redirects=True,
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert called is False
    assert "Пользователь с таким логином уже зарегистрирован" in html
    assert db_session.query(User).count() == before_count


def test_register_success_uses_canonical_login_hashes_password_and_logs_in(
    client, db_session, monkeypatch
):
    captured = {}

    def fake_exists(username):
        captured["username"] = username
        return True, "KirillZavadski"

    monkeypatch.setattr(register_module, "_github_user_exists", fake_exists)

    response = client.post(
        "/register",
        data={
            "username": "  kirillzavadski  ",
            "password": "my_strong_password",
            "access_token": "  ghp_token_123  ",
        },
        follow_redirects=False,
    )

    assert captured["username"] == "kirillzavadski"
    assert response.status_code == 302
    assert response.headers["Location"].rstrip("/").endswith("")

    created = User.query.filter_by(username="KirillZavadski").first()
    assert created is not None
    assert created.access_token == "ghp_token_123"
    assert created.check_password("my_strong_password") is True
    assert created.check_password("wrong_password") is False

    profile_resp = client.get("/profile", follow_redirects=False)
    assert profile_resp.status_code != 302


def test_register_success_with_empty_token_stores_none(client, monkeypatch):
    monkeypatch.setattr(register_module, "_github_user_exists", lambda u: (True, u))

    response = client.post(
        "/register",
        data={"username": "octocat", "password": "secret", "access_token": "   "},
        follow_redirects=False,
    )

    assert response.status_code == 302
    created = User.query.filter_by(username="octocat").first()
    assert created is not None
    assert created.access_token is None


def test_github_user_exists_200_returns_canonical_login(monkeypatch):
    captured = {}

    class DummyResponse:
        status_code = 200

        def json(self):
            return {"login": "Octocat"}

    def fake_get(url, headers=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr(register_module.requests, "get", fake_get)

    exists, info = register_module._github_user_exists("octocat")

    assert exists is True
    assert info == "Octocat"
    assert captured["url"].endswith("/users/octocat")
    assert captured["timeout"] == 5


@pytest.mark.parametrize("status_code", [403, 500, 503])
def test_github_user_exists_unexpected_status(monkeypatch, status_code):
    class DummyResponse:
        def __init__(self, code: int):
            self.status_code = code

        def json(self):
            return {}

    def fake_get(*args, **kwargs):
        return DummyResponse(status_code)

    monkeypatch.setattr(register_module.requests, "get", fake_get)

    exists, message = register_module._github_user_exists("ghost")

    assert exists is False
    assert message == f"Ошибка проверки пользователя на GitHub (код {status_code})"