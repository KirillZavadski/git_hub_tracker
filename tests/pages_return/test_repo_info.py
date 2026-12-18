from urllib.parse import parse_qs, urlparse

import pytest

from app.procedures.commits.service import CommitServiceError
from app.procedures.contributors.service import ContributorServiceError
from app.procedures.issues.service import IssueServiceError
from app.procedures.languages.service import LanguageServiceError
from app.procedures.pages_return import repo_info as repo_info_module
from app.procedures.tags.service import TagServiceError

REPO_URL = "/repos/KirillZavadski/release-tracker"


def _login(client, username="kirill", password="secret"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def _stub_all_getters(monkeypatch, *, commits=None, contributors=None, issues=None, languages=None):
    monkeypatch.setattr(repo_info_module, "fetch_repo_commits", lambda **kw: commits if commits is not None else [])
    monkeypatch.setattr(
        repo_info_module,
        "fetch_repo_contributors",
        lambda **kw: contributors if contributors is not None else [],
    )
    monkeypatch.setattr(repo_info_module, "fetch_repo_issues", lambda **kw: issues if issues is not None else [])
    monkeypatch.setattr(
        repo_info_module,
        "fetch_repo_languages",
        lambda **kw: languages if languages is not None else {},
    )


def test_repo_info_requires_authentication(client):
    get_resp = client.get(REPO_URL, follow_redirects=False)
    post_resp = client.post(REPO_URL, data={"action": "create_issue"}, follow_redirects=False)

    assert get_resp.status_code == 302
    assert "/login" in get_resp.headers["Location"]
    assert post_resp.status_code == 302
    assert "/login" in post_resp.headers["Location"]


def test_repo_info_get_loads_all_sections_and_trims_token(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="  ghp_repo_token  ")
    _login(client)

    calls = {}

    def fake_commits(owner, repo, token=None):
        calls["commits"] = (owner, repo, token)
        return [{"sha": "abc1234567", "message": "init commit"}]

    def fake_contributors(owner, repo, token=None):
        calls["contributors"] = (owner, repo, token)
        return [{"login": "KirillZavadski", "contributions": 15}]

    def fake_issues(owner, repo, token=None, state="open"):
        calls["issues"] = (owner, repo, token, state)
        return [{"number": 12, "title": "Fix 422 error"}]

    def fake_languages(owner, repo, token=None):
        calls["languages"] = (owner, repo, token)
        return {"Python": 9200, "HTML": 800}

    monkeypatch.setattr(repo_info_module, "fetch_repo_commits", fake_commits)
    monkeypatch.setattr(repo_info_module, "fetch_repo_contributors", fake_contributors)
    monkeypatch.setattr(repo_info_module, "fetch_repo_issues", fake_issues)
    monkeypatch.setattr(repo_info_module, "fetch_repo_languages", fake_languages)

    response = client.get(f"{REPO_URL}?username=KirillZavadski")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert calls["commits"] == ("KirillZavadski", "release-tracker", "ghp_repo_token")
    assert calls["contributors"] == ("KirillZavadski", "release-tracker", "ghp_repo_token")
    assert calls["issues"] == ("KirillZavadski", "release-tracker", "ghp_repo_token", "open")
    assert calls["languages"] == ("KirillZavadski", "release-tracker", "ghp_repo_token")
    assert "Fix 422 error" in html
    assert "Python" in html


def test_repo_info_get_collects_partial_service_errors(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="   ")
    _login(client)

    called = {
        "commits": False,
        "contributors": False,
        "issues": False,
        "languages": False,
    }

    def fail_commits(*args, **kwargs):
        called["commits"] = True
        raise CommitServiceError(500, "Commits unavailable")

    def fail_contributors(*args, **kwargs):
        called["contributors"] = True
        raise ContributorServiceError(403, "Contributors forbidden")

    def fail_issues(*args, **kwargs):
        called["issues"] = True
        raise IssueServiceError(422, "Issues validation failed")

    def fail_languages(*args, **kwargs):
        called["languages"] = True
        raise LanguageServiceError(404, "Languages not found")

    monkeypatch.setattr(repo_info_module, "fetch_repo_commits", fail_commits)
    monkeypatch.setattr(repo_info_module, "fetch_repo_contributors", fail_contributors)
    monkeypatch.setattr(repo_info_module, "fetch_repo_issues", fail_issues)
    monkeypatch.setattr(repo_info_module, "fetch_repo_languages", fail_languages)

    response = client.get(REPO_URL)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert all(called.values()), f"Not all services were mocked/called: {called}"

    for msg in (
        "Commits unavailable",
        "Contributors forbidden",
        "Issues validation failed"
    ):
        assert msg in html


def test_repo_info_post_create_issue_redirects_and_flashes(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="ghp_token")
    _login(client)

    captured = {}

    def fake_create_issue(owner, repo, title, token=None, body=None):
        captured.update(owner=owner, repo=repo, title=title, token=token, body=body)
        return {"number": 1}

    monkeypatch.setattr(repo_info_module, "create_repo_issue", fake_create_issue)

    response = client.post(
        f"{REPO_URL}?username=KirillZavadski",
        data={
            "action": "create_issue",
            "title": "  Add pytest suite  ",
            "body": "  Cover repo_info  ",
        },
        follow_redirects=False,
    )

    assert response.status_code == 302
    parsed = urlparse(response.headers["Location"])
    assert parsed.path == REPO_URL
    assert parse_qs(parsed.query).get("username") == ["KirillZavadski"]
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "title": "Add pytest suite",
        "token": "ghp_token",
        "body": "Cover repo_info",
    }

    followed = client.get(response.headers["Location"])
    assert "Задача успешно создана на GitHub" in followed.get_data(as_text=True)


def test_repo_info_post_close_issue_success(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="ghp_token")
    _login(client)

    captured = {}

    def fake_close(owner, repo, issue_number, token=None, state_reason="completed"):
        captured.update(
            owner=owner,
            repo=repo,
            issue_number=issue_number,
            token=token,
            state_reason=state_reason,
        )

    monkeypatch.setattr(repo_info_module, "close_repo_issue", fake_close)

    response = client.post(
        REPO_URL,
        data={
            "action": "close_issue",
            "issue_number": " 42 ",
            "state_reason": "not_planned",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "issue_number": 42,
        "token": "ghp_token",
        "state_reason": "not_planned",
    }
    assert "Задача #42 закрыта" in response.get_data(as_text=True)


def test_repo_info_post_create_tag_success(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="ghp_token")
    _login(client)

    captured = {}

    def fake_tag(owner, repo, tag_name, commit_sha, token=None):
        captured.update(owner=owner, repo=repo, tag_name=tag_name, commit_sha=commit_sha, token=token)

    monkeypatch.setattr(repo_info_module, "create_lightweight_tag", fake_tag)

    response = client.post(
        REPO_URL,
        data={
            "action": "create_tag",
            "tag_name": " v1.0.0 ",
            "commit_sha": " 1234567890abcdef ",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert captured == {
        "owner": "KirillZavadski",
        "repo": "release-tracker",
        "tag_name": "v1.0.0",
        "commit_sha": "1234567890abcdef",
        "token": "ghp_token",
    }
    assert "Тег v1.0.0 создан для коммита 1234567" in response.get_data(as_text=True)