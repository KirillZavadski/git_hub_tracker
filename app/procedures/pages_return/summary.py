from flask import render_template, request
from flask_login import current_user, login_required
from app.procedures.issues.service import (
    IssueServiceError,
    _github_request,
    fetch_repo_issues_and_prs,
)
from app.procedures.pages import pages_bp
from app.procedures.repos.cache import get_cached_repos, set_cached_repos


def _load_repos_for_user(username: str | None, token: str | None) -> list[dict]:
    cached = get_cached_repos(current_user.id, username)
    if cached is not None:
        return cached

    if username:
        endpoint = f"/users/{username}/repos"
        params = {"sort": "updated", "per_page": 100}
    else:
        endpoint = "/user/repos"
        params = {
            "sort": "updated",
            "per_page": 100,
            "affiliation": "owner,collaborator,organization_member",
        }

    raw_repos = _github_request(endpoint, method="GET", token=token, params=params)
    repos = raw_repos if isinstance(raw_repos, list) else []
    set_cached_repos(current_user.id, username, repos)
    return get_cached_repos(current_user.id, username) or []


def _enrich_items(items: list[dict], owner: str, repo_name: str, kind: str) -> list[dict]:
    repo_full_name = f"{owner}/{repo_name}"
    result: list[dict] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        enriched = dict(item)
        enriched["repo_full_name"] = repo_full_name
        enriched["repo_owner"] = owner
        enriched["repo_name"] = repo_name
        enriched["kind"] = kind
        result.append(enriched)
    return result


@pages_bp.route("/summary", methods=["GET"])
@login_required
def summary_page():
    token = (getattr(current_user, "access_token", None) or "").strip() or None
    target_username = (request.args.get("username") or "").strip() or current_user.username
    kind_filter = (request.args.get("kind") or "all").strip().lower()
    if kind_filter not in ("all", "issues", "prs"):
        kind_filter = "all"

    repos: list[dict] = []
    issues: list[dict] = []
    pull_requests: list[dict] = []
    errors: list[str] = []

    try:
        repos = _load_repos_for_user(username=target_username, token=token)
    except IssueServiceError as exc:
        errors.append(exc.message)

    for repo_info in repos:
        owner = repo_info.get("owner")
        repo_name = repo_info.get("name")
        if not owner or not repo_name:
            continue

        try:
            fetched = fetch_repo_issues_and_prs(
                owner=owner,
                repo=repo_name,
                token=token,
            )
            issues.extend(
                _enrich_items(fetched.get("issues", []), owner, repo_name, "issue")
            )
            pull_requests.extend(
                _enrich_items(
                    fetched.get("pull_requests", []), owner, repo_name, "pull_request"
                )
            )
        except IssueServiceError as exc:
            errors.append(f"{owner}/{repo_name}: {exc.message}")

    combined_items = [*issues, *pull_requests]
    if kind_filter == "issues":
        filtered_items = issues
    elif kind_filter == "prs":
        filtered_items = pull_requests
    else:
        filtered_items = combined_items

    return render_template(
        "summary.html",
        user=current_user,
        target_username=target_username,
        kind_filter=kind_filter,
        repos=repos,
        issues=issues,
        pull_requests=pull_requests,
        items=filtered_items,
        total_items_count=len(combined_items),
        errors=errors,
    )