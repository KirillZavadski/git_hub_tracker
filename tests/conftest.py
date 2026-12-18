import pytest
from app import create_app
from app.models.user import db

@pytest.fixture(scope="function", autouse=True)
def app():
    app = create_app()
    with app.app_context():
        db.create_all()
        print("table created")      #debug print
        yield app
        db.session.remove()
        db.drop_all()
        print("table removed")      #debug printimport inspect
import pytest
from sqlalchemy.pool import StaticPool

from app import create_app
from app.models.user import User, db


@pytest.fixture(scope="function", autouse=True)
def app():
    flask_app = create_app()
    flask_app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SECRET_KEY=flask_app.config.get("SECRET_KEY") or "test-secret-key",
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_ENGINE_OPTIONS={
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        },
    )

    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db_session(app):
    return db.session


@pytest.fixture
def create_user(app):
    def _create_user(
        username: str,
        password: str = "secret",
        access_token: str | None = None,
        is_admin: bool = False,
    ) -> User:
        kwargs = {"username": username}
        model_columns = set(User.__table__.columns.keys())

        if access_token is not None and "access_token" in model_columns:
            kwargs["access_token"] = access_token

        if "is_admin" in model_columns:
            kwargs["is_admin"] = is_admin
        elif "role" in model_columns and is_admin:
            kwargs["role"] = "admin"

        user = User(**kwargs)
        if hasattr(user, "set_password"):
            user.set_password(password)
        elif "password_hash" in model_columns:
            from werkzeug.security import generate_password_hash

            user.password_hash = generate_password_hash(password)

        db.session.add(user)
        db.session.commit()
        return user

    return _create_user

@pytest.fixture
def client(app):
    return app.test_client()