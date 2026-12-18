import pytest

from app.procedures.api import contributors as contributors_module
from app.procedures.contributors.service import ContributorServiceError

CONTRIBUTORS_URL = "/api/repos/KirillZavadski/release-tracker/contributors"


def test_get_repository_contributors_default_params_and_no_token(client, monkeypatch):
    captured = {}

    def fake_fetch(owner, repo, token=None, page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            page=page,
            per_page=per_page,
        )
        return [{"login": "KirillZavadski", "contributions": 42}]

    monkeypatch.setattr(contributors_module, "fetch_repo_contributors", fake_fetch)

    response = client.get(CONTRIBUTORS_URL)

    assert response.status_code == 200
    assert response.get_json() == [{"login": "KirillZavadski", "contributions": 42}]
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": None,
        "page": 1,
        "per_page": 30,
    }


def test_get_repository_contributors_passes_query_params_and_session_token(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = "ghp_session_token"

    captured = {}

    def fake_fetch(owner, repo, token=None, page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            page=page,
            per_page=per_page,
        )
        return []

    monkeypatch.setattr(contributors_module, "fetch_repo_contributors", fake_fetch)

    response = client.get(f"{CONTRIBUTORS_URL}?page=2&per_page=50")

    assert response.status_code == 200
    assert response.get_json() == []
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": "ghp_session_token",
        "page": 2,
        "per_page": 50,
    }


def test_get_repository_contributors_empty_session_token_passes_none(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = ""

    captured = {}

    def fake_fetch(owner, repo, token=None, page=1, per_page=30):
        captured["token"] = token
        return []

    monkeypatch.setattr(contributors_module, "fetch_repo_contributors", fake_fetch)

    response = client.get(CONTRIBUTORS_URL)

    assert response.status_code == 200
    assert captured["token"] is None


def test_contributor_service_error_without_rate_limit(client, monkeypatch):
    def fake_fetch(*args, **kwargs):
        raise ContributorServiceError(404, "Repository not found")

    monkeypatch.setattr(contributors_module, "fetch_repo_contributors", fake_fetch)

    response = client.get(CONTRIBUTORS_URL)

    assert response.status_code == 404
    assert response.get_json() == {"error": "Repository not found"}


def test_contributor_service_error_with_rate_limit(client, monkeypatch):
    rate_info = {"limit": 60, "remaining": 0, "reset": 1700000000}

    def fake_fetch(*args, **kwargs):
        raise ContributorServiceError(429, "API rate limit exceeded", rate_limit=rate_info)

    monkeypatch.setattr(contributors_module, "fetch_repo_contributors", fake_fetch)

    response = client.get(CONTRIBUTORS_URL)

    assert response.status_code == 429
    assert response.get_json() == {
        "error": "API rate limit exceeded",
        "rate_limit": rate_info,
    }