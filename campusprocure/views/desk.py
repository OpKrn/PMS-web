"""M6 - the procurement desk dashboard (FR-19)."""
from flask import Blueprint, g, render_template

from ..decorators import staff_required
from ..models import (db, Department, Requisition, PurchaseOrder, Vendor,
                      STATUS_SUBMITTED, STATUS_UNDER_REVIEW, STATUS_APPROVED)

bp = Blueprint("desk", __name__)


@bp.route("/desk")
@staff_required
def index():
    queue = (Requisition.query
             .filter(Requisition.status.in_([STATUS_SUBMITTED, STATUS_UNDER_REVIEW,
                                             STATUS_APPROVED]))
             .order_by(Requisition.created_at.desc())
             .all())
    counters = {
        "awaiting": Requisition.query.filter_by(status=STATUS_SUBMITTED).count(),
        "under_review": Requisition.query.filter_by(status=STATUS_UNDER_REVIEW).count(),
        "approved": Requisition.query.filter_by(status=STATUS_APPROVED).count(),
        "open_orders": PurchaseOrder.query.filter_by(status="Issued").count(),
    }
    departments = Department.query.order_by(Department.code).all()
    committed = sum(float(d.budget_committed or 0) for d in departments)
    return render_template("desk.html", queue=queue, counters=counters,
                           departments=departments, committed=committed,
                           vendor_count=Vendor.query.count())
