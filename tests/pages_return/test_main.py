import pytest
from app.procedures.pages_return import main as main_module
from app.procedures.repos.service import RepoServiceError


def test_main_page_anonymous_returns_empty_repos_without_api_call(client, monkeypatch):
    called = False

    def fake_fetch(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(main_module, "fetch_user_repositories", fake_fetch)

    response = client.get("/")

    assert response.status_code == 200
    assert called is False


def test_main_page_authenticated_uses_current_user_and_trimmed_token(
    client, create_user, monkeypatch
):
    create_user(
        username="kirill",
        password="secret",
        access_token="  ghp_test_token_123  ",
    )
    client.post("/login", data={"username": "kirill", "password": "secret"})

    captured = {}

    def fake_fetch(username, token=None):
        captured["username"] = username
        captured["token"] = token
        return [
            {"name": "release-tracker", "full_name": "kirill/release-tracker", "private": False},
            {"name": "private-infra", "full_name": "kirill/private-infra", "private": True},
        ]

    monkeypatch.setattr(main_module, "fetch_user_repositories", fake_fetch)

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert captured == {"username": "kirill", "token": "ghp_test_token_123"}
    assert "release-tracker" in html
    assert "private-infra" in html


def test_main_page_authenticated_empty_token_passes_none(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="   ")
    client.post("/login", data={"username": "kirill", "password": "secret"})

    captured = {}

    def fake_fetch(username, token=None):
        captured["username"] = username
        captured["token"] = token
        return []

    monkeypatch.setattr(main_module, "fetch_user_repositories", fake_fetch)

    response = client.get("/")

    assert response.status_code == 200
    assert captured == {"username": "kirill", "token": None}


def test_main_page_handles_repo_service_error(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="bad_token")
    client.post("/login", data={"username": "kirill", "password": "secret"})

    def fake_fetch(username, token=None):
        raise RepoServiceError(401, "Bad credentials")

    monkeypatch.setattr(main_module, "fetch_user_repositories", fake_fetch)

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Bad credentials" in html