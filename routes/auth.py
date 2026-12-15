from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import db, User

auth_bp = Blueprint("auth", __name__)

MIN_PASSWORD_LENGTH = 6


def _safe_next():
    target = request.args.get("next", "")
    parts = urlsplit(target)
    if target.startswith("/") and not parts.netloc and not parts.scheme:
        return target
    return url_for("dashboard.index")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(_safe_next())
        flash("Nume de utilizator sau parola gresita.", "danger")

    return render_template("auth.html", mode="login")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        error = None
        if not username or not email:
            error = "Completeaza numele de utilizator si emailul."
        elif len(password) < MIN_PASSWORD_LENGTH:
            error = f"Parola trebuie sa aiba cel putin {MIN_PASSWORD_LENGTH} caractere."
        elif User.query.filter_by(username=username).first():
            error = "Numele de utilizator este deja folosit."
        elif User.query.filter_by(email=email).first():
            error = "Exista deja un cont cu acest email."

        if error:
            flash(error, "danger")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Contul a fost creat.", "success")
            return redirect(url_for("dashboard.index"))

    return render_template("auth.html", mode="register")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("dashboard.index"))
