from flask import jsonify, request, session
from app.procedures.api import api_bp
from app.procedures.contributors.service import (
    ContributorServiceError,
    fetch_contributor_details,
    fetch_repo_contributors,
)


@api_bp.errorhandler(ContributorServiceError)
def handle_contributor_service_error(err: ContributorServiceError):
    body = {"error": err.message}
    if err.rate_limit is not None:
        body["rate_limit"] = err.rate_limit
    return jsonify(body), err.status_code


@api_bp.get("/repos/<owner>/<repo>/contributors")
def get_repository_contributors(owner: str, repo: str):
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=30, type=int)

    if page < 1 or per_page < 1 or per_page > 100:
        return jsonify({"error": "Параметры page (>= 1) и per_page (1..100) указаны неверно"}), 400

    token = session.get("github_token") or None
    contributors = fetch_repo_contributors(
        owner=owner,
        repo=repo,
        token=token,
        page=page,
        per_page=per_page,
    )
    return jsonify(contributors)


@api_bp.get("/contributors/<username>")
def get_contributor_profile(username: str):
    token = session.get("github_token") or None
    profile = fetch_contributor_details(username=username, token=token)
    return jsonify(profile)