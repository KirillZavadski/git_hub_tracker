from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from app import db
from app.procedures.repos.service import RepoServiceError, fetch_user_repositories
from app.procedures.pages import pages_bp

@pages_bp.route("/", methods=["GET"])
def main_page():
    if not current_user.is_authenticated:
        return render_template(
            "main_page.html",
            user=None,
            repos=[],
            target_username="",
            error=None,
        )

    target_username = (request.args.get("username") or current_user.username).strip()
    token = (current_user.access_token or "").strip() or None
    repos = []
    error = None

    try:
        repos = fetch_user_repositories(username=target_username, token=token) #fetch from repos/service.py
    except RepoServiceError as exc:
        error = exc.message
        flash(exc.message, "error")

    return render_template(
        "main_page.html",
        user=current_user,
        repos=repos,
        target_username=target_username,
        error=error,
    )