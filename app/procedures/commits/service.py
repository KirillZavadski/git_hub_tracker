from datetime import datetime, timezone
import requests

GITHUB_API_URL = "https://api.github.com"


class CommitServiceError(Exception):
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


def fetch_repo_commits(
    owner: str,
    repo: str,
    token: str | None = None,
    sha: str | None = None,
    page: int = 1,
    per_page: int = 30,
) -> list[dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "release-tracker-app",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    params: dict[str, str | int] = {
        "page": page,
        "per_page": per_page,
    }
    if sha:
        params["sha"] = sha

    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/commits"

    try:
        response = requests.get(url, headers=headers, params=params, timeout=5)
    except requests.RequestException as exc:
        raise CommitServiceError(502, f"Ошибка подключения к GitHub API: {exc}") from exc

    if response.status_code == 200:
        data = response.json()
        return data if isinstance(data, list) else []

    try:
        payload = response.json()
        github_message = payload.get("message") or "Ошибка при получении коммитов"
    except ValueError:
        github_message = response.text.strip() or "Ошибка при получении коммитов"

    rate_info = _extract_rate_limit_info(response)

    if _is_rate_limit_exceeded(response, github_message):
        reset_part = f" Лимит обновится в {rate_info['reset_at_utc']}." if rate_info["reset_at_utc"] else ""
        token_hint = (
            " Укажите токен доступа (access_token) в профиле, чтобы увеличить лимит запросов."
            if not token
            else " Текущий токен исчерпал лимит запросов."
        )
        raise CommitServiceError(
            403,
            f"Исчерпан лимит запросов к GitHub API (осталось: {rate_info['remaining'] if rate_info['remaining'] is not None else 0}).{reset_part}{token_hint}",
            rate_limit=rate_info,
        )

    raise CommitServiceError(response.status_code, github_message, rate_limit=rate_info)