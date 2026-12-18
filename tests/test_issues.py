import pytest

from app.procedures.api import issues as issues_module
from app.procedures.issues.service import IssueServiceError

ISSUES_URL = "/api/repos/KirillZavadski/release-tracker/issues"


def test_get_repository_issues_default_params_and_no_token(client, monkeypatch):
    captured = {}

    def fake_fetch(owner, repo, token=None, state="open", page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            state=state,
            page=page,
            per_page=per_page,
        )
        return [{"number": 1, "title": "Initial issue", "state": "open"}]

    monkeypatch.setattr(issues_module, "fetch_repo_issues", fake_fetch)

    response = client.get(ISSUES_URL)

    assert response.status_code == 200
    assert response.get_json() == [{"number": 1, "title": "Initial issue", "state": "open"}]
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": None,
        "state": "open",
        "page": 1,
        "per_page": 30,
    }


def test_get_repository_issues_passes_query_params_and_session_token(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = "ghp_session_token"

    captured = {}

    def fake_fetch(owner, repo, token=None, state="open", page=1, per_page=30):
        captured.update(
            owner=owner,
            repo=repo,
            token=token,
            state=state,
            page=page,
            per_page=per_page,
        )
        return []

    monkeypatch.setattr(issues_module, "fetch_repo_issues", fake_fetch)

    response = client.get(f"{ISSUES_URL}?state=closed&page=2&per_page=50")

    assert response.status_code == 200
    assert response.get_json() == []
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "token": "ghp_session_token",
        "state": "closed",
        "page": 2,
        "per_page": 50,
    }


def test_get_repository_issues_empty_session_token_passes_none(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = ""

    captured = {}

    def fake_fetch(owner, repo, token=None, state="open", page=1, per_page=30):
        captured["token"] = token
        return []

    monkeypatch.setattr(issues_module, "fetch_repo_issues", fake_fetch)

    response = client.get(ISSUES_URL)

    assert response.status_code == 200
    assert captured["token"] is None


@pytest.mark.parametrize(
    "query",
    [
        "?state=invalid",
        "?state=OPEN",
        "?page=0",
        "?page=-1",
        "?per_page=0",
        "?per_page=-10",
        "?per_page=101",
    ],
)
def test_get_repository_issues_invalid_params_return_400(client, monkeypatch, query):
    called = False

    def fake_fetch(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(issues_module, "fetch_repo_issues", fake_fetch)

    response = client.get(f"{ISSUES_URL}{query}")

    assert response.status_code == 400
    assert called is False


def test_get_repository_issue_detail_success(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["github_token"] = "ghp_detail_token"

    captured = {}

    def fake_detail(owner, repo, issue_number, token=None):
        captured.update(owner=owner, repo=repo, issue_number=issue_number, token=token)
        return {"number": 42, "title": "Fix 422", "state": "open"}

    monkeypatch.setattr(issues_module, "fetch_issue_details", fake_detail)

    response = client.get(f"{ISSUES_URL}/42")

    assert response.status_code == 200
    assert response.get_json() == {"number": 42, "title": "Fix 422", "state": "open"}
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "issue_number": 42,
        "token": "ghp_detail_token",
    }


def test_issue_service_error_without_rate_limit(client, monkeypatch):
    def fake_fetch(*args, **kwargs):
        raise IssueServiceError(404, "Issue not found")

    monkeypatch.setattr(issues_module, "fetch_issue_details", fake_fetch)

    response = client.get(f"{ISSUES_URL}/999")
    payload = response.get_json()

    assert response.status_code == 404
    assert payload == {"error": "Issue not found"}
    assert "rate_limit" not in payload