import os
import tempfile

import pytest

from app import create_app
from models import db


@pytest.fixture
def client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}",
    })
    yield app.test_client()
    with app.app_context():
        db.session.remove()
        db.engine.dispose()
    os.remove(path)


def test_unknown_city_shows_friendly_404(client):
    response = client.get("/?city_id=999")

    assert response.status_code == 404
    assert "Pagina nu a fost gasita" in response.get_data(as_text=True)


def test_unknown_page_shows_friendly_404(client):
    response = client.get("/nu-exista")

    assert response.status_code == 404
    assert "Inapoi la dashboard" in response.get_data(as_text=True)


def test_post_without_csrf_token_shows_friendly_400(client):
    response = client.post("/city/select", data={})

    assert response.status_code == 400
    assert "Reincarca pagina" in response.get_data(as_text=True)