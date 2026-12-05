from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from app import db
from app.procedures.commits.service import CommitServiceError, fetch_repo_commits
from app.procedures.issues.service import (
    IssueServiceError,
    close_repo_issue,
    create_repo_issue,
    fetch_repo_issues
)
from app.procedures.contributors.service import ContributorServiceError, fetch_repo_contributors
from app.procedures.languages.service import LanguageServiceError, fetch_repo_languages
from app.procedures.pages import pages_bp

@pages_bp.route("/repos/<owner>/<repo_name>", methods=["GET", "POST"])
@login_required
def repo_info_page(owner: str, repo_name: str):
    token = (getattr(current_user, "access_token", None) or "").strip() or None
    return_username = (request.args.get("username") or "").strip()
    issue_state = "open"

    def _redirect_back():
        return redirect(
            url_for(
                "pages.repo_info_page",
                owner=owner,
                repo_name=repo_name,
                username=return_username or None,
            )
        )

    if request.method == "POST":
        action = (request.form.get("action") or "").strip()

        try:
            if action == "create_issue":
                title = (request.form.get("title") or "").strip()
                body = (request.form.get("body") or "").strip() or None

                create_repo_issue(
                    owner=owner,
                    repo=repo_name,
                    title=title,
                    token=token,
                    body=body,
                )
                flash("Задача успешно создана на GitHub", "success")

            elif action == "close_issue":
                raw_number = (request.form.get("issue_number") or "").strip()
                if not raw_number.isdigit():
                    flash("Некорректный номер задачи", "error")
                    return _redirect_back()

                state_reason = (request.form.get("state_reason") or "completed").strip()
                close_repo_issue(
                    owner=owner,
                    repo=repo_name,
                    issue_number=int(raw_number),
                    token=token,
                    state_reason=state_reason,
                )
                flash(f"Задача #{raw_number} закрыта", "success")

            else:
                flash("Неизвестное действие", "error")

        except IssueServiceError as exc:
            flash(exc.message, "error")

        return _redirect_back()

    commits = []
    issues = []
    contributors = []
    languages = {}
    errors = []

    try:
        contributors = fetch_repo_contributors(owner=owner, repo=repo_name, token=token)
    except Exception as exc:
        errors.append(getattr(exc, "message", str(exc)))

    try:
        issues = fetch_repo_issues(
            owner=owner,
            repo=repo_name,
            token=token,
            state=issue_state,
        )
    except IssueServiceError as exc:
        errors.append(exc.message)

    try:
        languages = fetch_repo_languages(owner=owner, repo=repo_name, token=token)
    except LanguageServiceError as exc:
        errors.append(exc.message)

    return render_template(
        "repo_info.html",
        user=current_user,
        owner=owner,
        repo_name=repo_name,
        return_username=return_username,
        commits=commits,
        issues=issues,
        contributors=contributors,
        languages=languages,
        errors=errors,
    )