"""Public home page and the requester dashboard (FR-5, FR-7)."""
from decimal import Decimal

from flask import Blueprint, g, redirect, render_template, url_for

from ..decorators import login_required
from ..models import (db, Department, Requisition, Vendor, PurchaseOrder,
                      STATUS_SUBMITTED, STATUS_UNDER_REVIEW, STATUS_APPROVED,
                      STATUS_RECEIVED, ROLE_REQUESTER)

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    if g.get("user"):
        return redirect(url_for("main.dashboard"))
    stats = {
        "requisitions": Requisition.query.count(),
        "vendors": Vendor.query.count(),
        "departments": Department.query.count(),
    }
    return render_template("home.html", stats=stats)


@bp.route("/dashboard")
@login_required
def dashboard():
    user = g.user
    department = db.session.get(Department, user.department_id) if user.department_id else None

    if user.role == ROLE_REQUESTER:
        query = Requisition.query.filter_by(requester_id=user.id)
    else:
        query = Requisition.query

    requisitions = query.order_by(Requisition.created_at.desc()).all()
    waiting = [r for r in requisitions
               if r.status in (STATUS_SUBMITTED, STATUS_UNDER_REVIEW)]
    orders = [r for r in requisitions if r.purchase_order]
    received = [r for r in requisitions if r.status == STATUS_RECEIVED]

    counters = {
        "total": len(requisitions),
        "waiting": len(waiting),
        "orders": len(orders),
        "received": len(received),
        "approved": len([r for r in requisitions if r.status == STATUS_APPROVED]),
    }
    return render_template("dashboard.html", department=department,
                           requisitions=requisitions[:5], counters=counters)
