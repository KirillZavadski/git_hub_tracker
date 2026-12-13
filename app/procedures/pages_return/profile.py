from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.procedures.pages import pages_bp
from sqlalchemy.exc import SQLAlchemyError
import requests

def _fetch_github_profile(username: str, token: str | None = None) -> dict | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.get(
            f"https://api.github.com/users/{username}",
            headers=headers,
            timeout=5,
        )
        if response.status_code != 200:
            return None

        data = response.json()
        return {
            "name": data.get("name"),
            "avatar_url": data.get("avatar_url"),
            "followers": data.get("followers"),
            "following": data.get("following"),
        }
    except requests.RequestException:
        return None

@pages_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile_page():
    token_error = None
    token_saved = False

    if request.method == "POST":
        new_token = (request.form.get("access_token") or "").strip()
        if not new_token:
            token_error = "Введите ключ доступа."
        else:
            current_user.access_token = new_token
            try:
                db.session.commit()
                token_saved = True
            except SQLAlchemyError:
                db.session.rollback()
                token_error = "Не удалось сохранить токен в базе данных."

    token = (getattr(current_user, "access_token", None) or "").strip() or None
    github_profile = _fetch_github_profile(current_user.username, token=token)
    return render_template(
        "profile.html",
        user=current_user,
        github_profile=github_profile,
        token_error=token_error,
        token_saved=token_saved,
    )