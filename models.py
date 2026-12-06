from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

favorite_cities = db.Table(
    "favorite_cities",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("city_id", db.Integer, db.ForeignKey("cities.id"), primary_key=True),
)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    favorites = db.relationship(
        "City", secondary=favorite_cities, backref="favorited_by", lazy="dynamic"
    )
    alert_rules = db.relationship(
        "AlertRule", backref="user", lazy=True, cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class City(db.Model):
    __tablename__ = "cities"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(100), nullable=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    last_fetched_at = db.Column(db.DateTime, nullable=True)

    weather_records = db.relationship(
        "WeatherRecord", backref="city", lazy=True, cascade="all, delete-orphan"
    )
    alert_rules = db.relationship(
        "AlertRule", backref="city", lazy=True, cascade="all, delete-orphan"
    )


class WeatherRecord(db.Model):
    __tablename__ = "weather_records"

    id = db.Column(db.Integer, primary_key=True)
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id"), nullable=False)
    record_date = db.Column(db.Date, nullable=False)
    temp_max = db.Column(db.Float, nullable=True)
    temp_min = db.Column(db.Float, nullable=True)
    temp_mean = db.Column(db.Float, nullable=True)
    precip_sum = db.Column(db.Float, nullable=True)
    is_forecast = db.Column(db.Boolean, default=False, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("city_id", "record_date", name="uq_city_record_date"),
    )


class AlertRule(db.Model):
    __tablename__ = "alert_rules"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id"), nullable=False)
    metric = db.Column(db.String(32), nullable=False)    # ex: temp_min, temp_max, precip_sum
    operator = db.Column(db.String(8), nullable=False)   # ex: <, <=, >, >=
    threshold = db.Column(db.Float, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)