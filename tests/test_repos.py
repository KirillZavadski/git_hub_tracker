from app.procedures.api import repos as repos_module
from app.procedures.repos.service import RepoServiceError

REPOS_URL = "/api/repos"


def test_list_repositories_missing_username_returns_400(client, monkeypatch):
    called = False

    def fake_fetch(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(repos_module, "fetch_user_repositories", fake_fetch)

    response = client.get(REPOS_URL)

    assert response.status_code == 400
    assert response.get_json() == {"error": "Не указан username"}
    assert called is False


def test_list_repositories_query_username_and_session_token(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_username"] = "session_user"
        sess["github_token"] = "ghp_token"

    captured = {}

    def fake_fetch(username, token=None):
        captured.update(username=username, token=token)
        return [{"name": "release-tracker"}]

    monkeypatch.setattr(repos_module, "fetch_user_repositories", fake_fetch)

    response = client.get(f"{REPOS_URL}?username=query_user")

    assert response.status_code == 200
    assert response.get_json() == [{"name": "release-tracker"}]
    assert captured == {"username": "query_user", "token": "ghp_token"}


def test_list_repositories_fallback_to_session_username(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_username"] = "KirillZavadski"

    captured = {}

    def fake_fetch(username, token=None):
        captured.update(username=username, token=token)
        return []

    monkeypatch.setattr(repos_module, "fetch_user_repositories", fake_fetch)

    response = client.get(REPOS_URL)

    assert response.status_code == 200
    assert captured == {"username": "KirillZavadski", "token": None}


def test_repo_service_error_handler(client, monkeypatch):
    def fake_fetch(*args, **kwargs):
        raise RepoServiceError(403, "Forbidden")

    monkeypatch.setattr(repos_module, "fetch_user_repositories", fake_fetch)

    response = client.get(f"{REPOS_URL}?username=KirillZavadski")

    assert response.status_code == 403
    assert response.get_json() == {"error": "Forbidden"}