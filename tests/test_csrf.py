import os
import re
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
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}",
        "WTF_CSRF_ENABLED": True,
    })
    yield app.test_client()
    with app.app_context():
        db.session.remove()
        db.engine.dispose()
    os.remove(path)


def get_token(client, url):
    html = client.get(url).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def test_post_without_token_is_rejected(client):
    response = client.post("/city/select", data={
        "name": "Brasov", "country": "Romania",
        "latitude": "45.64", "longitude": "25.59"})

    assert response.status_code == 400


def test_register_form_contains_a_token(client):
    assert get_token(client, "/register")


def test_post_with_token_is_accepted(client):
    token = get_token(client, "/register")
    response = client.post("/register", data={
        "username": "ana", "email": "ana@example.com",
        "password": "secret1", "csrf_token": token})

    assert response.status_code == 302