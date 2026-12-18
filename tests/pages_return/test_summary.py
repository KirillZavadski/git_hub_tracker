import pytest

from app.procedures.issues.service import IssueServiceError
from app.procedures.pages_return import summary as summary_module


def _login(client, username="kirill", password="secret"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def test_summary_requires_authentication(client):
    resp = client.get("/summary", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_load_repos_for_user_uses_cache_hit(app, create_user, monkeypatch):
    user = create_user(username="kirill", password="secret")
    cached_repos = [{"owner": "kirill", "name": "cached-repo"}]

    github_called = False

    def fake_github_request(*args, **kwargs):
        nonlocal github_called
        github_called = True
        return []

    monkeypatch.setattr(summary_module, "get_cached_repos", lambda uid, uname: cached_repos)
    monkeypatch.setattr(summary_module, "_github_request", fake_github_request)

    with app.test_request_context("/summary"):
        monkeypatch.setattr(summary_module, "current_user", user)
        result = summary_module._load_repos_for_user("kirill", token="ghp_token")

    assert result == cached_repos
    assert github_called is False


def test_load_repos_for_user_cache_miss_with_username_and_without(app, create_user, monkeypatch):
    user = create_user(username="kirill", password="secret")
    store = {}
    calls = []

    def fake_get_cached(uid, uname):
        return store.get((uid, uname))

    def fake_set_cached(uid, uname, repos):
        store[(uid, uname)] = repos

    def fake_github_request(endpoint, method="GET", token=None, params=None):
        calls.append((endpoint, method, token, params))
        return [{"owner": "kirill", "name": "api-repo"}]

    monkeypatch.setattr(summary_module, "get_cached_repos", fake_get_cached)
    monkeypatch.setattr(summary_module, "set_cached_repos", fake_set_cached)
    monkeypatch.setattr(summary_module, "_github_request", fake_github_request)

    with app.test_request_context("/summary"):
        monkeypatch.setattr(summary_module, "current_user", user)

        repos_named = summary_module._load_repos_for_user("kirill", token="ghp_1")
        assert repos_named == [{"owner": "kirill", "name": "api-repo"}]
        assert calls[-1][0] == "/users/kirill/repos"

        repos_self = summary_module._load_repos_for_user(None, token="ghp_2")
        assert repos_self == [{"owner": "kirill", "name": "api-repo"}]
        assert calls[-1][0] == "/user/repos"
        assert calls[-1][3]["affiliation"] == "owner,collaborator,organization_member"


def test_summary_get_aggregates_issues_and_prs_from_cached_repos(client, create_user, monkeypatch):
    create_user(username="kirill", password="secret", access_token="  ghp_summary_token  ")
    _login(client)

    repos = [
        {"owner": "kirill", "name": "release-tracker"},
        {"owner": "kirill", "name": "dance-studio"},
        {"owner": "", "name": "broken-repo"},
    ]
    monkeypatch.setattr(summary_module, "_load_repos_for_user", lambda username, token: repos)

    fetched_calls = []

    def fake_fetch(owner, repo, token=None):
        fetched_calls.append((owner, repo, token))
        if repo == "release-tracker":
            return {
                "issues": [{"number": 10, "title": "Issue from tracker", "state": "open"}],
                "pull_requests": [{"number": 11, "title": "PR from tracker", "state": "open"}],
            }
        return {
            "issues": [{"number": 20, "title": "Issue from studio", "state": "open"}],
            "pull_requests": [],
        }

    monkeypatch.setattr(summary_module, "fetch_repo_issues_and_prs", fake_fetch)

    resp = client.get("/summary")
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert fetched_calls == [
        ("kirill", "release-tracker", "ghp_summary_token"),
        ("kirill", "dance-studio", "ghp_summary_token"),
    ]
    assert "Issue from tracker" in html
    assert "PR from tracker" in html
    assert "Issue from studio" in html


@pytest.mark.parametrize(
    ("kind_param", "expected_present", "expected_absent"),
    [
        ("all", ["Issue alpha", "PR beta"], []),
        ("issues", ["Issue alpha"], ["PR beta"]),
        ("prs", ["PR beta"], ["Issue alpha"]),
        ("invalid_kind", ["Issue alpha", "PR beta"], []),
    ],
)
def test_summary_kind_filtering(
    client, create_user, monkeypatch, kind_param, expected_present, expected_absent
):
    create_user(username="kirill", password="secret", access_token="ghp_token")
    _login(client)

    monkeypatch.setattr(
        summary_module,
        "_load_repos_for_user",
        lambda username, token: [{"owner": "kirill", "name": "repo-one"}],
    )
    monkeypatch.setattr(
        summary_module,
        "fetch_repo_issues_and_prs",
        lambda owner, repo, token=None: {
            "issues": [{"number": 1, "title": "Issue alpha", "state": "open"}],
            "pull_requests": [{"number": 2, "title": "PR beta", "state": "open"}],
        },
    )

    resp = client.get(f"/summary?kind={kind_param}")
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    for text in expected_present:
        assert text in html
    for text in expected_absent:
        assert text not in html