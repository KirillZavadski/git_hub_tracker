from flask import jsonify, request, session
from app.procedures.api import api_bp
from app.procedures.commits.service import CommitServiceError, fetch_repo_commits


@api_bp.errorhandler(CommitServiceError)
def handle_commit_service_error(err: CommitServiceError):
    body = {"error": err.message}
    if err.rate_limit is not None:
        body["rate_limit"] = err.rate_limit
    return jsonify(body), err.status_code


@api_bp.get("/repos/<owner>/<repo>/commits")
def get_repository_commits(owner: str, repo: str):
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=30, type=int)
    sha = request.args.get("sha", default=None, type=str)

    if page < 1 or per_page < 1 or per_page > 100:
        return jsonify({"error": "Параметры page (>= 1) и per_page (1..100) указаны неверно"}), 400

    token = session.get("github_token") or None
    commits = fetch_repo_commits(
        owner=owner,
        repo=repo,
        token=token,
        sha=sha,
        page=page,
        per_page=per_page,
    )
    return jsonify(commits)