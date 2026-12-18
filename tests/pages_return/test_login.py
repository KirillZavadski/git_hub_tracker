import pytest
from app.models.user import User
from urllib.parse import urlparse


def test_login_page_get_renders_form(client):
    response = client.get("/login")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "login" in html.lower() or "password" in html.lower()


def test_login_success_redirects_and_authenticates_user(client, create_user):
    create_user(username="kirill", password="correct_password")

    response = client.post(
        "/login",
        data={"username": "kirill", "password": "correct_password"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/"

    profile_response = client.get("/profile", follow_redirects=False)
    assert profile_response.status_code != 302


def test_login_wrong_password_flashes_error_and_stays_logged_out(client, create_user):
    create_user(username="kirill", password="correct_password")

    response = client.post(
        "/login",
        data={"username": "kirill", "password": "wrong_password"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Wrong data" in html

    profile_response = client.get("/profile", follow_redirects=False)
    assert profile_response.status_code == 302
    assert "/login" in profile_response.headers["Location"]


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "", "password": "secret"},
        {"username": "kirill", "password": ""},
        {},
    ],
)
def test_login_empty_credentials_returns_error(client, create_user, payload):
    create_user(username="kirill", password="secret")

    response = client.post("/login", data=payload, follow_redirects=True)

    assert response.status_code == 200
    assert "Wrong data" in response.get_data(as_text=True)