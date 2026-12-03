"""M3, M5 and M6 - raise, list, detail, quote, decide, order."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..decorators import login_required, staff_required
from ..utils import inr
from ..models import (db, Department, Requisition, Quotation, PurchaseOrder, Vendor,
                      CATEGORIES, STATUSES, STATUS_SUBMITTED, STATUS_UNDER_REVIEW,
                      STATUS_APPROVED, STATUS_REJECTED, STATUS_ORDERED,
                      STATUS_RECEIVED, VENDOR_ACTIVE, STAFF_ROLES,
                      next_requisition_number)

bp = Blueprint("requisitions", __name__, url_prefix="/requisitions")


def _visible_requisitions():
    user = g.user
    query = Requisition.query
    if user.role not in STAFF_ROLES and user.role != "finance":
        query = query.filter(Requisition.requester_id == user.id)
    return query


def _get_or_404(requisition_id):
    req = db.session.get(Requisition, requisition_id)
    if req is None:
        abort(404)
    if g.user.role not in STAFF_ROLES and g.user.role != "finance" \
            and req.requester_id != g.user.id:
        abort(403)
    return req


def comparative_statement(req):
    """FR-14: rank by amount, mark L1, show the difference from the lowest."""
    quotes = sorted(req.quotations, key=lambda q: (float(q.amount), q.delivery_days))
    rows = []
    lowest = float(quotes[0].amount) if quotes else 0.0
    for index, quote in enumerate(quotes, start=1):
        difference = float(quote.amount) - lowest
        rows.append({
            "rank": "L%d" % index,
            "is_lowest": index == 1,
            "quotation": quote,
            "difference": difference,
        })
    return rows


@bp.route("/")
@login_required
def index():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or ""
    category = request.args.get("category") or ""

    query = _visible_requisitions()
    if q:
        query = query.filter(Requisition.title.ilike("%%%s%%" % q))
    if status in STATUSES:
        query = query.filter(Requisition.status == status)
    if category in CATEGORIES:
        query = query.filter(Requisition.category == category)
    requisitions = query.order_by(Requisition.created_at.desc()).all()

    return render_template("requisitions/list.html", requisitions=requisitions,
                           statuses=STATUSES, categories=CATEGORIES,
                           filters={"q": q, "status": status, "category": category})


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    if g.user.role not in (STAFF_ROLES + ("requester",)):
        abort(403)

    department = db.session.get(Department, g.user.department_id) \
        if g.user.department_id else None

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        justification = (request.form.get("justification") or "").strip()
        category = request.form.get("category") or ""
        needed_by = request.form.get("needed_by") or ""
        raw_cost = (request.form.get("estimated_cost") or "").strip()

        errors = []
        if not title:
            errors.append("Title is required.")
        if not justification:
            errors.append("Justification is required.")
        if category not in CATEGORIES:
            errors.append("Choose a category.")
        cost = None
        try:
            cost = Decimal(raw_cost)
        except (InvalidOperation, ValueError):
            errors.append("Estimated cost must be a number.")
        else:
            if cost <= 0:
                errors.append("Estimated cost must be greater than zero.")
        parsed_date = None
        if needed_by:
            try:
                parsed_date = datetime.strptime(needed_by, "%Y-%m-%d").date()
            except ValueError:
                errors.append("Needed-by date is not valid.")
        if department is None:
            errors.append("Your account has no department; contact the finance office.")

        if errors:
            for message in errors:
                flash(message, "bad")
            return render_template("requisitions/new.html", categories=CATEGORIES,
                                   department=department, form=request.form), 400

        requisition = Requisition(
            number=next_requisition_number(),
            requester_id=g.user.id,
            department_id=department.id,
            title=title,
            justification=justification,
            category=category,
            estimated_cost=cost,
            needed_by=parsed_date,
            status=STATUS_SUBMITTED,
        )
        db.session.add(requisition)
        db.session.commit()
        flash("Requisition %s submitted to the purchase cell." % requisition.number, "ok")
        return redirect(url_for("requisitions.detail", requisition_id=requisition.id))

    return render_template("requisitions/new.html", categories=CATEGORIES,
                           department=department, form={})


@bp.route("/<int:requisition_id>")
@login_required
def detail(requisition_id):
    req = _get_or_404(requisition_id)
    department = db.session.get(Department, req.department_id)
    vendors = Vendor.query.filter_by(status=VENDOR_ACTIVE).order_by(Vendor.name).all()
    return render_template("requisitions/detail.html", req=req,
                           department=department,
                           statement=comparative_statement(req),
                           vendors=vendors)


@bp.route("/<int:requisition_id>/quotations", methods=["POST"])
@staff_required
def add_quotation(requisition_id):
    req = _get_or_404(requisition_id)
    vendor_id = request.form.get("vendor_id") or ""
    raw_amount = (request.form.get("amount") or "").strip()
    raw_days = (request.form.get("delivery_days") or "7").strip()
    note = (request.form.get("note") or "").strip()

    vendor = db.session.get(Vendor, int(vendor_id)) if vendor_id.isdigit() else None
    if vendor is None:
        flash("Choose a vendor to record a quotation against.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))
    if vendor.status != VENDOR_ACTIVE:
        flash("%s is blacklisted and cannot quote." % vendor.name, "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    try:
        amount = Decimal(raw_amount)
    except (InvalidOperation, ValueError):
        flash("Quotation amount must be a number.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))
    if amount <= 0:
        flash("Quotation amount must be greater than zero.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    try:
        delivery_days = max(1, int(raw_days))
    except ValueError:
        delivery_days = 7

    if Quotation.query.filter_by(requisition_id=req.id, vendor_id=vendor.id).first():
        flash("%s already has a quotation on this requisition." % vendor.name, "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    quotation = Quotation(requisition_id=req.id, vendor_id=vendor.id, amount=amount,
                          delivery_days=delivery_days, note=note, recorded_by=g.user.id)
    db.session.add(quotation)
    if req.status == STATUS_SUBMITTED:
        req.status = STATUS_UNDER_REVIEW
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("That quotation already exists for this vendor.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    flash("Quotation from %s recorded." % vendor.name, "ok")
    return redirect(url_for("requisitions.detail", requisition_id=req.id))


@bp.route("/<int:requisition_id>/decision", methods=["POST"])
@staff_required
def decide(requisition_id):
    req = _get_or_404(requisition_id)
    decision = (request.form.get("decision") or "").strip()
    note = (request.form.get("officer_note") or "").strip()

    mapping = {
        "review": STATUS_UNDER_REVIEW,
        "approve": STATUS_APPROVED,
        "reject": STATUS_REJECTED,
    }
    if decision not in mapping:
        flash("Invalid decision value.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    if req.status in (STATUS_ORDERED, STATUS_RECEIVED):
        flash("This requisition is already %s and cannot be decided again."
              % req.status.lower(), "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    if mapping[decision] == STATUS_APPROVED and g.user.role != "approver":
        flash("Only the approver can sanction a purchase.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    req.status = mapping[decision]
    req.officer_note = note or req.officer_note
    db.session.commit()
    flash("Decision recorded: requisition %s." % req.status.lower(), "ok")
    return redirect(url_for("requisitions.detail", requisition_id=req.id))


@bp.route("/<int:requisition_id>/order", methods=["POST"])
@staff_required
def issue_order(requisition_id):
    req = _get_or_404(requisition_id)
    quotation_id = request.form.get("quotation_id") or ""

    if req.purchase_order is not None:
        flash("A purchase order already exists for this requisition.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))
    if req.status != STATUS_APPROVED:
        flash("Only an approved requisition can be ordered.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    quotation = db.session.get(Quotation, int(quotation_id)) \
        if quotation_id.isdigit() else None
    if quotation is None or quotation.requisition_id != req.id:
        flash("Choose one of this requisition's quotations.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    department = db.session.get(Department, req.department_id)
    amount = Decimal(quotation.amount)

    if amount > Decimal(str(department.available)):
        flash("Order of %s exceeds the %s available balance of %s."
              % (inr(amount), department.code, inr(department.available)), "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    order = PurchaseOrder(
        po_number=next_po_number(),
        requisition_id=req.id,
        quotation_id=quotation.id,
        vendor_id=quotation.vendor_id,
        amount=amount,
        issued_on=date.today(),
        status="Issued",
    )
    db.session.add(order)
    department.budget_committed = Decimal(str(department.budget_committed)) + amount
    req.status = STATUS_ORDERED
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("The order could not be issued; nothing was committed.", "bad")
        return redirect(url_for("requisitions.detail", requisition_id=req.id))

    flash("Purchase order %s issued and %s committed." % (order.po_number, inr(amount)), "ok")
    return redirect(url_for("requisitions.detail", requisition_id=req.id))



def next_po_number():
    year = date.today().year
    prefix = "PO-%d-" % year
    count = PurchaseOrder.query.filter(PurchaseOrder.po_number.like(prefix + "%")).count()
    return "%s%04d" % (prefix, count + 1)
