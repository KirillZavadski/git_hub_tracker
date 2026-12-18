import pytest

from app.procedures.commits import commits as commits_module
from app.procedures.commits.service import CommitServiceError

COMMITS_URL = "/api/repos/KirillZavadski/release-tracker/commits"


def test_get_repository_commits_default_params_and_no_token(client, monkeypatch):
    captured = {}

    def fake_fetch(owner, repo, token=None, sha=None, page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            sha=sha,
            page=page,
            per_page=per_page,
        )
        return [{"sha": "abc1234", "commit": {"message": "initial commit"}}]

    monkeypatch.setattr(commits_module, "fetch_repo_commits", fake_fetch)

    response = client.get(COMMITS_URL)

    assert response.status_code == 200
    assert response.get_json() == [{"sha": "abc1234", "commit": {"message": "initial commit"}}]
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": None,
        "sha": None,
        "page": 1,
        "per_page": 30,
    }


def test_get_repository_commits_passes_query_params_and_session_token(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = "ghp_session_token"

    captured = {}

    def fake_fetch(owner, repo, token=None, sha=None, page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            sha=sha,
            page=page,
            per_page=per_page,
        )
        return []

    monkeypatch.setattr(commits_module, "fetch_repo_commits", fake_fetch)

    response = client.get(f"{COMMITS_URL}?page=2&per_page=50&sha=deadbeef")

    assert response.status_code == 200
    assert response.get_json() == []
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": "ghp_session_token",
        "sha": "deadbeef",
        "page": 2,
        "per_page": 50,
    }


def test_get_repository_commits_empty_session_token_passes_none(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = ""

    captured = {}

    def fake_fetch(owner, repo, token=None, sha=None, page=1, per_page=30):
        captured["token"] = token
        return []

    monkeypatch.setattr(commits_module, "fetch_repo_commits", fake_fetch)

    response = client.get(COMMITS_URL)

    assert response.status_code == 200
    assert captured["token"] is None


@pytest.mark.parametrize(
    "query",
    [
        "?page=0",
        "?page=-1",
        "?per_page=0",
        "?per_page=-10",
        "?per_page=101",
    ],
)
def test_get_repository_commits_invalid_pagination_returns_400(client, monkeypatch, query):
    called = False

    def fake_fetch(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(commits_module, "fetch_repo_commits", fake_fetch)

    response = client.get(f"{COMMITS_URL}{query}")
    payload = response.get_json()

    assert response.status_code == 400
    assert called is False
    assert "page" in payload["error"] and "per_page" in payload["error"]


def test_commit_service_error_with_rate_limit(client, monkeypatch):
    rate_info = {"limit": 60, "remaining": 0, "reset": 1700000000}

    def fake_fetch(*args, **kwargs):
        raise CommitServiceError(429, "API rate limit exceeded", rate_limit=rate_info)

    monkeypatch.setattr(commits_module, "fetch_repo_commits", fake_fetch)

    response = client.get(COMMITS_URL)
    payload = response.get_json()

    assert response.status_code == 429
    assert payload == {
        "error": "API rate limit exceeded",
        "rate_limit": rate_info,
    }