from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from app import db
import requests
from app.procedures.pages import pages_bp, GITHUB_API_URL

def _github_user_exists(username: str) -> tuple[bool, str | None]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-tracker-app",
    }
    try:
        resp = requests.get(f"{GITHUB_API_URL}/users/{username}", headers=headers, timeout=5)
    except requests.RequestException:
        return False, "Не удалось связаться с GitHub API для проверки логина"

    if resp.status_code == 200:
        data = resp.json()
        return True, data.get("login", username)
    if resp.status_code == 404:
        return False, f"Пользователь '{username}' не найден на GitHub"
    return False, f"Ошибка проверки пользователя на GitHub (код {resp.status_code})"

@pages_bp.route("/register", methods=["GET", "POST"])
def register_page():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        access_token = (request.form.get("access_token") or "").strip() or None

        if not username or not password:
            flash("Укажите имя пользователя GitHub и пароль", "error")
            return render_template("register.html", username=username, access_token=access_token or "")

        if User.query.filter(User.username.ilike(username)).first():
            flash("Пользователь с таким логином уже зарегистрирован", "error")
            return render_template("register.html", username=username, access_token=access_token or "")

        exists, info = _github_user_exists(username)
        if not exists:
            flash(info or "Пользователь не найден на GitHub", "error")
            return render_template("register.html", username=username, access_token=access_token or "")

        canonical_login = info or username
        new_user = User(
            username=canonical_login,
            access_token=access_token,
        )
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)
        return redirect(url_for("pages.main_page"))

    return render_template("register.html", username="", access_token="")