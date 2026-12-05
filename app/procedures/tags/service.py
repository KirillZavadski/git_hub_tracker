import requests

GITHUB_API_URL = "https://api.github.com"


class TagServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def create_lightweight_tag(
    owner: str,
    repo: str,
    tag_name: str,
    commit_sha: str,
    token: str | None,
) -> dict:
    clean_tag = (tag_name or "").removeprefix("refs/tags/").strip()
    clean_sha = (commit_sha or "").strip()

    if not clean_tag:
        raise TagServiceError(400, "Имя тега не может быть пустым")
    if not clean_sha:
        raise TagServiceError(400, "Не указан SHA коммита")
    if not token:
        raise TagServiceError(401, "Для создания тега необходим токен доступа (access_token)")

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "release-tracker-app",
    }
    payload = {
        "ref": f"refs/tags/{clean_tag}",
        "sha": clean_sha,
    }

    try:
        response = requests.post(
            f"{GITHUB_API_URL}/repos/{owner}/{repo}/git/refs",
            headers=headers,
            json=payload,
            timeout=5,
        )
    except requests.RequestException as exc:
        raise TagServiceError(502, f"Ошибка подключения к GitHub API: {exc}") from exc

    if response.status_code in (200, 201):
        return response.json() if response.text.strip() else {}

    try:
        data = response.json()
        message = data.get("message") or "Не удалось создать тег на GitHub"
    except ValueError:
        message = response.text.strip() or "Не удалось создать тег на GitHub"

    raise TagServiceError(response.status_code, message)