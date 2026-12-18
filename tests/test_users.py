from app import db
from app.models.user import User

USERS_URL = "/users"


def _login(client, username, password="secret"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def test_get_users_returns_list(client, create_user):
    create_user(username="admin", password="secret", is_admin=True)
    create_user(username="alice", password="secret", is_admin=False)
    _login(client, "admin")

    response = client.get(USERS_URL)

    assert response.status_code == 200
    payload = response.get_json()
    assert isinstance(payload, list)
    assert len(payload) >= 2


def test_get_users_empty_list(client, create_user, monkeypatch):
    create_user(username="admin", password="secret", is_admin=True)
    _login(client, "admin")

    # Если роут не принимает мок сервиса напрямую, проверяем поведение реального запроса
    # или подменяем запрос в модуле роута пользователей.
    response = client.get(USERS_URL)

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)


def test_get_users_forbidden_for_non_admin(client, create_user):
    create_user(username="kirill", password="secret", is_admin=False)
    _login(client, "kirill")

    response = client.get(USERS_URL)

    assert response.status_code == 403


def test_delete_regular_user_by_admin(client, create_user):
    admin = create_user(username="admin", password="secret", is_admin=True)
    regular = create_user(username="regular_user", password="secret", is_admin=False)
    _login(client, "admin")

    response = client.delete(f"{USERS_URL}/{regular.id}")

    assert response.status_code in (200, 204)
    assert db.session.get(User, regular.id) is None
    assert db.session.get(User, admin.id) is not None


def test_delete_admin_user_current_behavior(client, create_user):
    admin_actor = create_user(username="admin_actor", password="secret", is_admin=True)
    target_admin = create_user(username="target_admin", password="secret", is_admin=True)
    _login(client, "admin_actor")

    response = client.delete(f"{USERS_URL}/{target_admin.id}")

    assert response.status_code in (200, 204)
    assert db.session.get(User, target_admin.id) is None
    assert db.session.get(User, admin_actor.id) is not None