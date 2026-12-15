import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-weatherboard-2026")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'weatherboard.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CACHE_TTL_MINUTES = 60
    LIVE_TTL_MINUTES = 5
    API_TIMEOUT_SECONDS = 5