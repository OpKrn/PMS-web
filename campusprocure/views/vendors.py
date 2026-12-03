"""M4 - vendor registration, list, search, blacklisting."""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..decorators import login_required, staff_required
from ..models import db, Vendor, CATEGORIES, VENDOR_ACTIVE, VENDOR_BLACKLISTED

bp = Blueprint("vendors", __name__, url_prefix="/vendors")


@bp.route("/")
@login_required
def index():
    q = (request.args.get("q") or "").strip()
    category = request.args.get("category") or ""
    status = request.args.get("status") or ""

    query = Vendor.query
    if q:
        query = query.filter(Vendor.name.ilike("%%%s%%" % q))
    if category in CATEGORIES:
        query = query.filter(Vendor.category == category)
    if status in (VENDOR_ACTIVE, VENDOR_BLACKLISTED):
        query = query.filter(Vendor.status == status)
    vendors = query.order_by(Vendor.name).all()

    return render_template("vendors/list.html", vendors=vendors,
                           categories=CATEGORIES,
                           filters={"q": q, "category": category, "status": status})


@bp.route("/new", methods=["GET", "POST"])
@staff_required
def new():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        category = request.form.get("category") or ""
        gstin = (request.form.get("gstin") or "").strip().upper()
        email = (request.form.get("email") or "").strip()
        phone = (request.form.get("phone") or "").strip()

        errors = []
        if not name:
            errors.append("Vendor name is required.")
        if category not in CATEGORIES:
            errors.append("Choose a category.")
        if len(gstin) != 15:
            errors.append("GSTIN must be exactly 15 characters.")
        if errors:
            for message in errors:
                flash(message, "bad")
            return render_template("vendors/new.html", categories=CATEGORIES,
                                   form=request.form), 400

        vendor = Vendor(name=name, category=category, gstin=gstin, email=email,
                        phone=phone, status=VENDOR_ACTIVE)
        db.session.add(vendor)
        db.session.commit()
        flash("%s registered." % vendor.name, "ok")
        return redirect(url_for("vendors.index"))

    return render_template("vendors/new.html", categories=CATEGORIES, form={})


@bp.route("/<int:vendor_id>/toggle", methods=["POST"])
@staff_required
def toggle(vendor_id):
    vendor = db.session.get(Vendor, vendor_id)
    if vendor is None:
        abort(404)
    vendor.status = VENDOR_BLACKLISTED if vendor.is_active else VENDOR_ACTIVE
    db.session.commit()
    flash("%s is now %s." % (vendor.name, vendor.status.lower()), "ok")
    return redirect(request.referrer or url_for("vendors.index"))
