import requests


class LanguageServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def fetch_repo_languages(
    owner: str,
    repo: str,
    token: str | None = None,
    timeout: float = 10.0,
) -> dict[str, int]:
    clean_owner = (owner or "").strip()
    clean_repo = (repo or "").strip()
    if not clean_owner or not clean_repo:
        raise LanguageServiceError("Не указан владелец или название репозитория", status_code=400)

    url = f"https://api.github.com/repos/{clean_owner}/{clean_repo}/languages"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    clean_token = (token or "").strip()
    if clean_token:
        headers["Authorization"] = f"Bearer {clean_token}"

    try:
        response = requests.get(url, headers=headers, timeout=timeout)
    except requests.Timeout as exc:
        raise LanguageServiceError("Превышено время ожидания ответа от GitHub API", status_code=504) from exc
    except requests.RequestException as exc:
        raise LanguageServiceError("Ошибка сети при обращении к GitHub API", status_code=502) from exc

    if response.status_code == 401:
        raise LanguageServiceError("Неверный или просроченный GitHub токен", status_code=401)
    if response.status_code == 403:
        raise LanguageServiceError("Доступ запрещён или превышен лимит запросов GitHub API", status_code=403)
    if response.status_code == 404:
        raise LanguageServiceError("Репозиторий не найден или недоступен", status_code=404)
    if response.status_code >= 400:
        raise LanguageServiceError(f"Ошибка GitHub API (статус {response.status_code})", status_code=502)

    try:
        data = response.json()
    except ValueError as exc:
        raise LanguageServiceError("Некорректный JSON-ответ от GitHub API", status_code=502) from exc

    if not isinstance(data, dict):
        raise LanguageServiceError("Неожиданный формат данных о языках от GitHub API", status_code=502)

    result: dict[str, int] = {}
    for lang_name, byte_count in data.items():
        if isinstance(lang_name, str) and isinstance(byte_count, (int, float)):
            result[lang_name] = int(byte_count)

    return result