from flask import jsonify, request, session
from app.procedures.api import api_bp
from app.procedures.repos.service import RepoServiceError, fetch_user_repositories


@api_bp.errorhandler(RepoServiceError)
def handle_repo_service_error(err: RepoServiceError):
    return jsonify({"error": err.message}), err.status_code


@api_bp.get("/repos")
def list_repositories():
    username = request.args.get("username") or session.get("github_username")
    if not username:
        return jsonify({"error": "Не указан username"}), 400

    token = session.get("github_token")
    repos = fetch_user_repositories(username=username, token=token)
    return jsonify(repos)