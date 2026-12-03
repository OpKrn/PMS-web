"""M1 - registration, login, logout."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)

from ..decorators import login_required
from ..models import (db, Department, User, ROLE_REQUESTER, ROLES, ROLE_LABELS)

bp = Blueprint("auth", __name__)


def _departments():
    return Department.query.order_by(Department.code).all()


@bp.route("/register", methods=["GET", "POST"])
def register():
    departments = _departments()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        department_id = request.form.get("department_id") or ""

        errors = []
        if not name:
            errors.append("Name is required.")
        if "@" not in email or "." not in email:
            errors.append("Enter a valid e-mail address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if not department_id:
            errors.append("Choose a department.")
        if email and User.query.filter_by(email=email).first():
            errors.append("An account with that e-mail already exists.")

        if errors:
            for message in errors:
                flash(message, "bad")
            return render_template("auth/register.html", departments=departments,
                                   form=request.form), 400

        user = User(name=name, email=email, role=ROLE_REQUESTER,
                    department_id=int(department_id))
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Account created. Sign in to raise your first requisition.", "ok")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", departments=departments, form={})


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("E-mail or password is incorrect.", "bad")
            return render_template("auth/login.html", form=request.form), 401
        session.clear()
        session["uid"] = user.id
        session.permanent = False
        flash("Signed in as %s." % user.name, "ok")
        target = request.args.get("next") or ""
        if not target.startswith("/"):
            target = url_for("desk.index") if user.is_staff else url_for("main.dashboard")
        return redirect(target)

    return render_template("auth/login.html", form={})


@bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "ok")
    return redirect(url_for("main.home"))
