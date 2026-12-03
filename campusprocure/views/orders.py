"""M6 - purchase order list and goods receipt."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..decorators import login_required, staff_required
from ..models import (db, PurchaseOrder, Requisition, STATUS_RECEIVED, STAFF_ROLES)

bp = Blueprint("orders", __name__, url_prefix="/orders")


@bp.route("/")
@login_required
def index():
    query = PurchaseOrder.query
    if g.user.role not in STAFF_ROLES and g.user.role != "finance":
        query = query.join(Requisition).filter(Requisition.requester_id == g.user.id)
    orders = query.order_by(PurchaseOrder.issued_on.desc(), PurchaseOrder.id.desc()).all()
    return render_template("orders/list.html", orders=orders)


@bp.route("/<int:order_id>/receive", methods=["POST"])
@staff_required
def receive(order_id):
    order = db.session.get(PurchaseOrder, order_id)
    if order is None:
        abort(404)
    if order.status == "Received":
        flash("That order is already marked received.", "bad")
        return redirect(url_for("orders.index"))
    if order.status == "Cancelled":
        flash("A cancelled order cannot be received.", "bad")
        return redirect(url_for("orders.index"))

    order.status = "Received"
    order.received_on = date.today()
    order.requisition.status = STATUS_RECEIVED
    db.session.commit()
    flash("%s marked received; the requisition is closed." % order.po_number, "ok")
    return redirect(request.referrer or url_for("orders.index"))
