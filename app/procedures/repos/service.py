import requests

GITHUB_API_URL = "https://api.github.com"


class RepoServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def fetch_user_repositories(username: str, token: str | None = None) -> list[dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "release-tracker-app",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if token:
        url = f"{GITHUB_API_URL}/user/repos"
        params = {"sort": "updated", "per_page": 100, "affiliation": "owner,collaborator,organization_member"}
    else:
        url = f"{GITHUB_API_URL}/users/{username}/repos"
        params = {"sort": "updated", "per_page": 100}

    try:
        response = requests.get(url, headers=headers, params=params, timeout=5)
    except requests.RequestException as exc:
        raise RepoServiceError(502, f"Ошибка соединения с GitHub API: {exc}") from exc

    if response.status_code != 200:
        try:
            payload = response.json()
            message = payload.get("message") or "Ошибка при получении репозиториев"
        except ValueError:
            message = response.text.strip() or "Ошибка при получении репозиториев"
        raise RepoServiceError(response.status_code, message)

    data = response.json()
    return data if isinstance(data, list) else []