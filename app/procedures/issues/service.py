from datetime import datetime, timezone
import requests

GITHUB_API_URL = "https://api.github.com"


class IssueServiceError(Exception):
    def __init__(self, status_code: int, message: str, rate_limit: dict | None = None):
        self.status_code = status_code
        self.message = message
        self.rate_limit = rate_limit
        super().__init__(message)


def _format_reset_time(reset_header: str | None) -> str | None:
    if not reset_header or not reset_header.isdigit():
        return None
    reset_dt = datetime.fromtimestamp(int(reset_header), tz=timezone.utc)
    return reset_dt.strftime("%H:%M:%S UTC")


def _extract_rate_limit_info(response: requests.Response) -> dict:
    limit = response.headers.get("X-RateLimit-Limit")
    remaining = response.headers.get("X-RateLimit-Remaining")
    used = response.headers.get("X-RateLimit-Used")
    reset_at = _format_reset_time(response.headers.get("X-RateLimit-Reset"))
    return {
        "limit": int(limit) if limit and limit.isdigit() else None,
        "remaining": int(remaining) if remaining and remaining.isdigit() else None,
        "used": int(used) if used and used.isdigit() else None,
        "reset_at_utc": reset_at,
    }


def _is_rate_limit_exceeded(response: requests.Response, github_message: str) -> bool:
    remaining = response.headers.get("X-RateLimit-Remaining")
    if response.status_code == 429:
        return True
    if response.status_code == 403 and (
        remaining == "0" or "rate limit" in github_message.lower()
    ):
        return True
    return False


def _github_request(
    endpoint: str,
    method: str = "GET",
    token: str | None = None,
    params: dict | None = None,
    json_data: dict | None = None,
) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "release-tracker-app",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method=method.upper(),
            url=f"{GITHUB_API_URL}{endpoint}",
            headers=headers,
            params=params,
            json=json_data,
            timeout=5,
        )
    except requests.RequestException as exc:
        raise IssueServiceError(502, f"Ошибка подключения к GitHub API: {exc}") from exc

    if response.status_code in (200, 201):
        if not response.text.strip():
            return {}
        return response.json()

    try:
        payload = response.json()
        github_message = payload.get("message") or "Ошибка при запросе к GitHub API"
    except ValueError:
        github_message = response.text.strip() or "Ошибка при запросе к GitHub API"

    rate_info = _extract_rate_limit_info(response)

    if _is_rate_limit_exceeded(response, github_message):
        remaining_val = rate_info["remaining"] if rate_info["remaining"] is not None else 0
        reset_part = f" Лимит обновится в {rate_info['reset_at_utc']}." if rate_info["reset_at_utc"] else ""
        token_hint = (
            " Укажите токен доступа (access_token), чтобы увеличить лимит запросов."
            if not token
            else " Текущий токен исчерпал лимит запросов."
        )
        raise IssueServiceError(
            403,
            f"Исчерпан лимит запросов к GitHub API (осталось: {remaining_val}).{reset_part}{token_hint}",
            rate_limit=rate_info,
        )

    raise IssueServiceError(response.status_code, github_message, rate_limit=rate_info)

def fetch_repo_issues_and_prs(
    owner: str,
    repo: str,
    token: str | None = None,
    state: str = "open",
    page: int = 1,
    per_page: int = 30,
) -> dict[str, list[dict]]:
    data = _github_request(
        f"/repos/{owner}/{repo}/issues",
        method="GET",
        token=token,
        params={"state": state, "page": page, "per_page": per_page},
    )
    if not isinstance(data, list):
        return {"issues": [], "pull_requests": []}

    issues: list[dict] = []
    pull_requests: list[dict] = []

    for item in data:
        if not isinstance(item, dict):
            continue
        if "pull_request" in item:
            pull_requests.append(item)
        else:
            issues.append(item)

    return {
        "issues": issues,
        "pull_requests": pull_requests,
    }

def fetch_repo_issues(
    owner: str,
    repo: str,
    token: str | None = None,
    state: str = "open",
    page: int = 1,
    per_page: int = 30,
) -> list[dict]:
    data = _github_request(
        f"/repos/{owner}/{repo}/issues",
        method="GET",
        token=token,
        params={"state": state, "page": page, "per_page": per_page},
    )
    if not isinstance(data, list):
        return []
    return [item for item in data if "pull_request" not in item]


def fetch_issue_details(
    owner: str,
    repo: str,
    issue_number: int,
    token: str | None = None,
) -> dict:
    issue = _github_request(
        f"/repos/{owner}/{repo}/issues/{issue_number}",
        method="GET",
        token=token,
    )
    comments = _github_request(
        f"/repos/{owner}/{repo}/issues/{issue_number}/comments",
        method="GET",
        token=token,
        params={"per_page": 100},
    )
    return {
        "issue": issue if isinstance(issue, dict) else {},
        "comments": comments if isinstance(comments, list) else [],
    }


def create_repo_issue(
    owner: str,
    repo: str,
    title: str,
    token: str | None,
    body: str | None = None,
    labels: list[str] | None = None,
) -> dict:
    clean_title = (title or "").strip()
    if not clean_title:
        raise IssueServiceError(400, "Заголовок issue не может быть пустым")
    if not token:
        raise IssueServiceError(401, "Для создания issue необходим токен доступа (access_token)")

    payload: dict = {"title": clean_title}
    if body is not None and body.strip():
        payload["body"] = body.strip()
    if labels is not None:
        payload["labels"] = [lbl.strip() for lbl in labels if lbl and lbl.strip()]

    data = _github_request(
        f"/repos/{owner}/{repo}/issues",
        method="POST",
        token=token,
        json_data=payload,
    )
    return data if isinstance(data, dict) else {}


def close_repo_issue(
    owner: str,
    repo: str,
    issue_number: int,
    token: str | None,
    state_reason: str = "completed",
) -> dict:
    if not token:
        raise IssueServiceError(401, "Для закрытия issue необходим токен доступа (access_token)")

    payload = {
        "state": "closed",
        "state_reason": state_reason,
    }
    data = _github_request(
        f"/repos/{owner}/{repo}/issues/{issue_number}",
        method="PATCH",
        token=token,
        json_data=payload,
    )
    return data if isinstance(data, dict) else {}