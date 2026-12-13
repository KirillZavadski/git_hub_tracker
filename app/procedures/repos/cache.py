import time
from typing import Any

DEFAULT_TTL_SECONDS = 180
_REPO_CACHE: dict[tuple[Any, ...], tuple[float, list[dict]]] = {}


def make_repo_cache_key(user_id: Any, username: str | None) -> tuple[Any, ...]:
    clean_username = (username or "").strip().lower()
    return (user_id, clean_username)


def get_cached_repos(
    user_id: Any,
    username: str | None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> list[dict] | None:
    key = make_repo_cache_key(user_id, username)
    entry = _REPO_CACHE.get(key)
    if not entry:
        return None

    saved_at, repos = entry
    if (time.monotonic() - saved_at) > ttl_seconds:
        _REPO_CACHE.pop(key, None)
        return None

    return list(repos)


def set_cached_repos(
    user_id: Any,
    username: str | None,
    repos: list[dict],
) -> None:
    key = make_repo_cache_key(user_id, username)
    compact_repos: list[dict] = []
    for repo in repos:
        if not isinstance(repo, dict):
            continue
        owner_obj = repo.get("owner")
        owner_login = (
            owner_obj.get("login")
            if isinstance(owner_obj, dict)
            else repo.get("owner")
        )
        name = repo.get("name")
        if not owner_login or not name:
            continue
        compact_repos.append(
            {
                "id": repo.get("id"),
                "name": name,
                "owner": owner_login,
                "full_name": repo.get("full_name") or f"{owner_login}/{name}",
                "private": bool(repo.get("private", False)),
                "html_url": repo.get("html_url") or f"https://github.com/{owner_login}/{name}",
                "description": repo.get("description"),
            }
        )
    _REPO_CACHE[key] = (time.monotonic(), compact_repos)


def clear_repo_cache() -> None:
    _REPO_CACHE.clear()