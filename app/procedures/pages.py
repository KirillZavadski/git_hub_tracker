from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from app import db
import requests
from app.procedures.repos.service import RepoServiceError, fetch_user_repositories

pages_bp = Blueprint('pages', __name__)


GITHUB_API_URL = "https://api.github.com"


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
        repos = fetch_user_repositories(username=target_username, token=token)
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

@pages_bp.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('pages.main_page'))
        
        flash('Wrong data', 'error')
        
    return render_template('login.html')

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

@pages_bp.route('/services/<int:service_id>/releases')
@login_required
def releases_page(service_id):
    return render_template('releases.html', service_id=service_id, is_admin=bool(getattr(current_user, 'is_admin', False)))

@pages_bp.route('/profile')
@login_required
def profile_page():
    return render_template('profile.html', user=current_user)

@pages_bp.route('/logout', methods=['POST', 'GET'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('pages.login_page'))