from flask import jsonify, request, session
from app.procedures.api import api_bp
from app.procedures.issues.service import (
    IssueServiceError,
    fetch_issue_details,
    fetch_repo_issues,
)


@api_bp.errorhandler(IssueServiceError)
def handle_issue_service_error(err: IssueServiceError):
    body = {"error": err.message}
    if err.rate_limit is not None:
        body["rate_limit"] = err.rate_limit
    return jsonify(body), err.status_code


@api_bp.get("/repos/<owner>/<repo>/issues")
def get_repository_issues(owner: str, repo: str):
    state = request.args.get("state", default="open", type=str)
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=30, type=int)

    if state not in {"open", "closed", "all"}:
        return jsonify({"error": "Параметр state должен быть одним из: open, closed, all"}), 400
    if page < 1 or per_page < 1 or per_page > 100:
        return jsonify({"error": "Параметры page (>= 1) и per_page (1..100) указаны неверно"}), 400

    token = session.get("github_token") or None
    issues = fetch_repo_issues(
        owner=owner,
        repo=repo,
        token=token,
        state=state,
        page=page,
        per_page=per_page,
    )
    return jsonify(issues)


@api_bp.get("/repos/<owner>/<repo>/issues/<int:issue_number>")
def get_repository_issue_detail(owner: str, repo: str, issue_number: int):
    if issue_number < 1:
        return jsonify({"error": "Номер issue должен быть положительным числом"}), 400

    token = session.get("github_token") or None
    details = fetch_issue_details(
        owner=owner,
        repo=repo,
        issue_number=issue_number,
        token=token,
    )
    return jsonify(details)