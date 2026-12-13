from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from app import db
import requests
# from app.procedures.repos.service import RepoServiceError, fetch_user_repositories
from app.procedures.commits.service import CommitServiceError, fetch_repo_commits
from app.procedures.issues.service import (
    IssueServiceError,
    close_repo_issue,
    create_repo_issue,
    fetch_repo_issues
)
from app.procedures.contributors.service import ContributorServiceError, fetch_repo_contributors
from app.procedures.languages.service import LanguageServiceError, fetch_repo_languages

pages_bp = Blueprint('pages', __name__)


GITHUB_API_URL = "https://api.github.com"

from app.procedures.pages_return import (
    login,
    main,
    profile,
    register,
    repo_info,
    summary
)


def _parse_csv_or_list(raw_values: list[str] | None) -> list[str]:
    if not raw_values:
        return []
    result: list[str] = []
    for item in raw_values:
        for part in item.split(","):
            cleaned = part.strip()
            if cleaned and cleaned not in result:
                result.append(cleaned)
    return result

# def _fetch_github_profile(username: str, token: str | None = None) -> dict | None:
#     headers = {
#         "Accept": "application/vnd.github+json",
#         "X-GitHub-Api-Version": "2022-11-28",
#     }
#     if token:
#         headers["Authorization"] = f"Bearer {token}"

#     try:
#         response = requests.get(
#             f"https://api.github.com/users/{username}",
#             headers=headers,
#             timeout=5,
#         )
#         if response.status_code != 200:
#             return None

#         data = response.json()
#         return {
#             "name": data.get("name"),
#             "avatar_url": data.get("avatar_url"),
#             "followers": data.get("followers"),
#             "following": data.get("following"),
#         }
#     except requests.RequestException:
#         return None

# def _github_user_exists(username: str) -> tuple[bool, str | None]:
#     headers = {
#         "Accept": "application/vnd.github+json",
#         "User-Agent": "github-tracker-app",
#     }
#     try:
#         resp = requests.get(f"{GITHUB_API_URL}/users/{username}", headers=headers, timeout=5)
#     except requests.RequestException:
#         return False, "Не удалось связаться с GitHub API для проверки логина"

#     if resp.status_code == 200:
#         data = resp.json()
#         return True, data.get("login", username)
#     if resp.status_code == 404:
#         return False, f"Пользователь '{username}' не найден на GitHub"
#     return False, f"Ошибка проверки пользователя на GitHub (код {resp.status_code})"

# @pages_bp.route("/", methods=["GET"])
# def main_page():
#     if not current_user.is_authenticated:
#         return render_template(
#             "main_page.html",
#             user=None,
#             repos=[],
#             target_username="",
#             error=None,
#         )

#     target_username = (request.args.get("username") or current_user.username).strip()
#     token = (current_user.access_token or "").strip() or None
#     repos = []
#     error = None

#     try:
#         repos = fetch_user_repositories(username=target_username, token=token)
#     except RepoServiceError as exc:
#         error = exc.message
#         flash(exc.message, "error")

#     return render_template(
#         "main_page.html",
#         user=current_user,
#         repos=repos,
#         target_username=target_username,
#         error=error,
#     )

# @pages_bp.route('/login', methods=['GET', 'POST'])
# def login_page():
#     if request.method == 'POST':
#         username = request.form.get('username')
#         password = request.form.get('password')

#         user = User.query.filter_by(username=username).first()
#         if user and user.check_password(password):
#             login_user(user)
#             return redirect(url_for('pages.main_page'))
        
#         flash('Wrong data', 'error')
        
#     return render_template('login.html')

# @pages_bp.route("/register", methods=["GET", "POST"])
# def register_page():
#     if request.method == "POST":
#         username = (request.form.get("username") or "").strip()
#         password = request.form.get("password") or ""
#         access_token = (request.form.get("access_token") or "").strip() or None

#         if not username or not password:
#             flash("Укажите имя пользователя GitHub и пароль", "error")
#             return render_template("register.html", username=username, access_token=access_token or "")

#         if User.query.filter(User.username.ilike(username)).first():
#             flash("Пользователь с таким логином уже зарегистрирован", "error")
#             return render_template("register.html", username=username, access_token=access_token or "")

#         exists, info = _github_user_exists(username)
#         if not exists:
#             flash(info or "Пользователь не найден на GitHub", "error")
#             return render_template("register.html", username=username, access_token=access_token or "")

#         canonical_login = info or username
#         new_user = User(
#             username=canonical_login,
#             access_token=access_token,
#         )
#         new_user.set_password(password)

#         db.session.add(new_user)
#         db.session.commit()

#         login_user(new_user)
#         return redirect(url_for("pages.main_page"))

#     return render_template("register.html", username="", access_token="")


# @pages_bp.route("/repos/<owner>/<repo_name>", methods=["GET", "POST"])
# @login_required
# def repo_info_page(owner: str, repo_name: str):
#     token = (getattr(current_user, "access_token", None) or "").strip() or None
#     return_username = (request.args.get("username") or "").strip()
#     issue_state = "open"

#     def _redirect_back():
#         return redirect(
#             url_for(
#                 "pages.repo_info_page",
#                 owner=owner,
#                 repo_name=repo_name,
#                 username=return_username or None,
#             )
#         )

#     if request.method == "POST":
#         action = (request.form.get("action") or "").strip()

#         try:
#             if action == "create_issue":
#                 title = (request.form.get("title") or "").strip()
#                 body = (request.form.get("body") or "").strip() or None

#                 create_repo_issue(
#                     owner=owner,
#                     repo=repo_name,
#                     title=title,
#                     token=token,
#                     body=body,
#                 )
#                 flash("Задача успешно создана на GitHub", "success")

#             elif action == "close_issue":
#                 raw_number = (request.form.get("issue_number") or "").strip()
#                 if not raw_number.isdigit():
#                     flash("Некорректный номер задачи", "error")
#                     return _redirect_back()

#                 state_reason = (request.form.get("state_reason") or "completed").strip()
#                 close_repo_issue(
#                     owner=owner,
#                     repo=repo_name,
#                     issue_number=int(raw_number),
#                     token=token,
#                     state_reason=state_reason,
#                 )
#                 flash(f"Задача #{raw_number} закрыта", "success")

#             else:
#                 flash("Неизвестное действие", "error")

#         except IssueServiceError as exc:
#             flash(exc.message, "error")

#         return _redirect_back()

#     commits = []
#     issues = []
#     contributors = []
#     languages = {}
#     errors = []

#     try:
#         contributors = fetch_repo_contributors(owner=owner, repo=repo_name, token=token)
#     except Exception as exc:
#         errors.append(getattr(exc, "message", str(exc)))

#     try:
#         issues = fetch_repo_issues(
#             owner=owner,
#             repo=repo_name,
#             token=token,
#             state=issue_state,
#         )
#     except IssueServiceError as exc:
#         errors.append(exc.message)

#     try:
#         languages = fetch_repo_languages(owner=owner, repo=repo_name, token=token)
#     except LanguageServiceError as exc:
#         errors.append(exc.message)

#     return render_template(
#         "repo_info.html",
#         user=current_user,
#         owner=owner,
#         repo_name=repo_name,
#         return_username=return_username,
#         commits=commits,
#         issues=issues,
#         contributors=contributors,
#         languages=languages,
#         errors=errors,
#     )


# @pages_bp.route("/profile", methods=["GET", "POST"])
# @login_required
# def profile_page():
#     token_error = None
#     token_saved = False

#     if request.method == "POST":
#         current_token = (getattr(current_user, "access_token", None) or "").strip()
#         if current_token:
#             token_error = "Токен уже задан."
#         else:
#             new_token = (request.form.get("access_token") or "").strip()
#             if not new_token:
#                 token_error = "Введите ключ доступа."
#             else:
#                 current_user.access_token = new_token
#                 db.session.commit()
#                 token_saved = True

#     token = (getattr(current_user, "access_token", None) or "").strip() or None
#     github_profile = _fetch_github_profile(current_user.username, token=token)
#     return render_template(
#         "profile.html",
#         user=current_user,
#         github_profile=github_profile,
#         token_error=token_error,
#         token_saved=token_saved,
#     )

@pages_bp.route('/logout', methods=['POST', 'GET'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('pages.login_page'))