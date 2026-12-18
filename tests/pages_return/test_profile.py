import pytest
import requests
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models.user import User
from app.procedures.pages_return import profile as profile_module


def _login(client, username="kirill", password="secret"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def test_profile_requires_authentication(client):
    get_resp = client.get("/profile", follow_redirects=False)
    post_resp = client.post("/profile", data={"access_token": "ghp_new"}, follow_redirects=False)

    assert get_resp.status_code == 302
    assert "/login" in get_resp.headers["Location"]
    assert post_resp.status_code == 302
    assert "/login" in post_resp.headers["Location"]


def test_profile_get_passes_username_and_trimmed_token(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="  ghp_saved_token  ")
    _login(client)

    captured = {}

    def fake_fetch(username, token=None):
        captured["username"] = username
        captured["token"] = token
        return {
            "name": "Kirill",
            "avatar_url": "https://example.com/avatar.png",
            "followers": 10,
            "following": 5,
        }

    monkeypatch.setattr(profile_module, "_fetch_github_profile", fake_fetch)

    response = client.get("/profile")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert captured == {"username": "kirill", "token": "ghp_saved_token"}
    assert "Kirill" in html


def test_profile_get_with_blank_token_passes_none(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="   ")
    _login(client)

    captured = {}

    def fake_fetch(username, token=None):
        captured["username"] = username
        captured["token"] = token
        return None

    monkeypatch.setattr(profile_module, "_fetch_github_profile", fake_fetch)

    response = client.get("/profile")

    assert response.status_code == 200
    assert captured == {"username": "kirill", "token": None}


def test_profile_post_replaces_existing_token_in_db(client, create_user, monkeypatch):
    user = create_user(username="kirill", password="secret", access_token="ghp_old_token")
    _login(client)

    monkeypatch.setattr(profile_module, "_fetch_github_profile", lambda u, token=None: None)

    response = client.post(
        "/profile",
        data={"access_token": "  ghp_new_token_456  "},
        follow_redirects=False,
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "токен" in html.lower() or "сохран" in html.lower()

    updated = db.session.get(User, user.id)
    assert updated.access_token == "ghp_new_token_456"


@pytest.mark.parametrize("bad_token", ["", "   ", None])
def test_profile_post_empty_token_does_not_overwrite_db(client, create_user, monkeypatch, bad_token):
    user = create_user(username="kirill", password="secret", access_token="ghp_keep_me")
    _login(client)

    monkeypatch.setattr(profile_module, "_fetch_github_profile", lambda u, token=None: None)

    data = {} if bad_token is None else {"access_token": bad_token}
    response = client.post("/profile", data=data)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Введите ключ доступа." in html

    unchanged = db.session.get(User, user.id)
    assert unchanged.access_token == "ghp_keep_me"


def test_fetch_github_profile_success_and_headers(monkeypatch):
    captured = {}

    class DummyResponse:
        status_code = 200

        def json(self):
            return {
                "name": "Kirill Zavadski",
                "avatar_url": "https://avatars.githubusercontent.com/u/1",
                "followers": 42,
                "following": 12,
                "extra_field": "ignored",
            }

    def fake_get(url, headers=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr(profile_module.requests, "get", fake_get)

    result = profile_module._fetch_github_profile("KirillZavadski", token="ghp_secret")

    assert captured["url"] == "https://api.github.com/users/KirillZavadski"
    assert captured["headers"]["Authorization"] == "Bearer ghp_secret"
    assert captured["timeout"] == 5
    assert result == {
        "name": "Kirill Zavadski",
        "avatar_url": "https://avatars.githubusercontent.com/u/1",
        "followers": 42,
        "following": 12,
    }


@pytest.mark.parametrize("status_code", [401, 403, 404, 500])
def test_fetch_github_profile_non_200_returns_none(monkeypatch, status_code):
    class DummyResponse:
        def __init__(self, code: int):
            self.status_code = code

        def json(self):
            return {}

    def fake_get(*args, **kwargs):
        return DummyResponse(status_code)

    monkeypatch.setattr(profile_module.requests, "get", fake_get)

    assert profile_module._fetch_github_profile("token") is None


def test_fetch_github_profile_request_exception_returns_none(monkeypatch):
    def fake_get(*args, **kwargs):
        raise requests.RequestException("timeout")

    monkeypatch.setattr(profile_module.requests, "get", fake_get)

    assert profile_module._fetch_github_profile("kirill") is None