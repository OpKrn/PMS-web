"""One test per functional requirement, driven through the real routes."""
from decimal import Decimal

import pytest

from campusprocure import create_app, indian_group
from campusprocure.models import (db, Department, User, Vendor, Requisition,
                                  Quotation, PurchaseOrder, next_requisition_number)

PASSWORD = "campus123"


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(tmp_path / "test.db"),
    })
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, email, password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password},
                       follow_redirects=True)


def make_requisition(app, status="Submitted", cost=10000, dept="CSE",
                     owner="requester@campus.test", title="Test item"):
    with app.app_context():
        requester = User.query.filter_by(email=owner).first()
        department = Department.query.filter_by(code=dept).first()
        req = Requisition(number=next_requisition_number(),
                          requester_id=requester.id,
                          department_id=department.id,
                          title=title,
                          justification="Needed for the semester.",
                          category="Stationery",
                          estimated_cost=Decimal(cost),
                          status=status)
        db.session.add(req)
        db.session.commit()
        return req.id


def add_quote(app, req_id, vendor_index=0, amount=9000, days=5):
    with app.app_context():
        vendor = Vendor.query.order_by(Vendor.id).all()[vendor_index]
        officer = User.query.filter_by(email="officer@campus.test").first()
        quote = Quotation(requisition_id=req_id, vendor_id=vendor.id,
                          amount=Decimal(amount), delivery_days=days,
                          recorded_by=officer.id)
        db.session.add(quote)
        db.session.commit()
        return quote.id


def committed(app, code="CSE"):
    with app.app_context():
        return float(Department.query.filter_by(code=code).first().budget_committed)


# ---------------------------------------------------------------- FR-20 seeding
def test_fr20_seed_creates_three_of_each(app):
    with app.app_context():
        assert Department.query.count() == 3
        assert User.query.count() == 3
        assert Vendor.query.count() == 3
        assert User.query.filter_by(email="officer@campus.test").first().check_password(PASSWORD)


def test_fr20_themed_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Page not found" in response.data


# ---------------------------------------------------------------- FR-1 register
def test_fr01_register_creates_requester(client, app):
    response = client.post("/register", data={
        "name": "New Teacher", "email": "new@campus.test",
        "password": "longenough", "department_id": "1"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        user = User.query.filter_by(email="new@campus.test").first()
        assert user is not None
        assert user.role == "requester"
        assert user.password_hash != "longenough"


def test_fr01_register_rejects_short_password(client, app):
    response = client.post("/register", data={
        "name": "X", "email": "x@campus.test", "password": "short",
        "department_id": "1"})
    assert response.status_code == 400
    with app.app_context():
        assert User.query.filter_by(email="x@campus.test").first() is None


# ---------------------------------------------------------------- FR-2 login
def test_fr02_login_good_and_bad(client):
    assert client.post("/login", data={"email": "requester@campus.test",
                                       "password": "wrong"}).status_code == 401
    response = client.post("/login", data={"email": "requester@campus.test",
                                           "password": PASSWORD})
    assert response.status_code == 302


# ---------------------------------------------------------------- FR-3 RBAC
def test_fr03_requester_cannot_open_desk(client):
    login(client, "requester@campus.test")
    assert client.get("/desk").status_code == 403


def test_fr03_officer_can_open_desk(client):
    login(client, "officer@campus.test")
    assert client.get("/desk").status_code == 200


# ---------------------------------------------------------------- FR-4 logout
def test_fr04_logout_ends_session(client):
    login(client, "requester@campus.test")
    client.get("/logout")
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# ---------------------------------------------------------------- FR-5 budget
def test_fr05_dashboard_shows_budget(client):
    login(client, "requester@campus.test")
    body = client.get("/dashboard").get_data(as_text=True)
    assert "Department budget" in body
    assert "12,00,000" in body


# ---------------------------------------------------------------- FR-6 raise
def test_fr06_raise_requisition(client, app):
    login(client, "requester@campus.test")
    response = client.post("/requisitions/new", data={
        "title": "Graph paper", "category": "Stationery",
        "estimated_cost": "1500", "needed_by": "2026-12-20",
        "justification": "For the drawing lab."})
    assert response.status_code == 302
    with app.app_context():
        req = Requisition.query.filter_by(title="Graph paper").first()
        assert req.status == "Submitted"
        assert req.number.startswith("REQ-")


def test_fr06_rejects_zero_cost(client, app):
    login(client, "requester@campus.test")
    response = client.post("/requisitions/new", data={
        "title": "Free thing", "category": "Stationery",
        "estimated_cost": "0", "justification": "None."})
    assert response.status_code == 400
    with app.app_context():
        assert Requisition.query.filter_by(title="Free thing").first() is None


# ---------------------------------------------------------------- FR-7 list/detail
def test_fr07_detail_visible_to_owner_and_blocked_for_others(client, app):
    req_id = make_requisition(app)
    login(client, "requester@campus.test")
    assert client.get("/requisitions/%d" % req_id).status_code == 200

    client.get("/logout")
    client.post("/register", data={"name": "Other", "email": "other@campus.test",
                                   "password": "longenough", "department_id": "1"})
    login(client, "other@campus.test", "longenough")
    assert client.get("/requisitions/%d" % req_id).status_code == 403


# ---------------------------------------------------------------- FR-9 vendor
def test_fr09_vendor_gstin_must_be_fifteen(client, app):
    login(client, "officer@campus.test")
    bad = client.post("/vendors/new", data={
        "name": "Short GSTIN Co", "category": "Stationery", "gstin": "19AAACN1234F1Z"})
    assert bad.status_code == 400

    good = client.post("/vendors/new", data={
        "name": "Correct GSTIN Co", "category": "Stationery",
        "gstin": "19AAACN1234F1Z5", "email": "a@b.in", "phone": "999"})
    assert good.status_code == 302
    with app.app_context():
        vendor = Vendor.query.filter_by(name="Correct GSTIN Co").first()
        assert vendor is not None and vendor.status == "Active"


# ---------------------------------------------------------------- FR-10 blacklist
def test_fr10_blacklist_blocks_quotation(client, app):
    login(client, "officer@campus.test")
    with app.app_context():
        vendor_id = Vendor.query.order_by(Vendor.id).first().id
    client.post("/vendors/%d/toggle" % vendor_id)
    with app.app_context():
        assert db.session.get(Vendor, vendor_id).status == "Blacklisted"

    req_id = make_requisition(app, status="Under review")
    client.post("/requisitions/%d/quotations" % req_id,
                data={"vendor_id": str(vendor_id), "amount": "5000", "delivery_days": "5"})
    with app.app_context():
        assert Quotation.query.filter_by(requisition_id=req_id).count() == 0


# ---------------------------------------------------------------- FR-11 search
def test_fr11_vendor_search_and_filter(client, app):
    login(client, "officer@campus.test")
    body = client.get("/vendors/?q=Nova").get_data(as_text=True)
    assert "Nova Infotech" in body
    assert "Metro Systems" not in body

    body = client.get("/vendors/?category=Lab%20equipment").get_data(as_text=True)
    assert "Metro Systems" in body
    assert "Nova Infotech" not in body


# ---------------------------------------------------------------- FR-12 / FR-13
def test_fr12_record_quotation(client, app):
    req_id = make_requisition(app, status="Under review")
    login(client, "officer@campus.test")
    with app.app_context():
        vendor_id = Vendor.query.order_by(Vendor.id).first().id
    response = client.post("/requisitions/%d/quotations" % req_id,
                           data={"vendor_id": str(vendor_id), "amount": "7500",
                                 "delivery_days": "4", "note": "GST inclusive"})
    assert response.status_code == 302
    with app.app_context():
        assert Quotation.query.filter_by(requisition_id=req_id).count() == 1


def test_fr13_duplicate_quotation_refused(client, app):
    req_id = make_requisition(app, status="Under review")
    login(client, "officer@campus.test")
    with app.app_context():
        vendor_id = Vendor.query.order_by(Vendor.id).first().id
    payload = {"vendor_id": str(vendor_id), "amount": "7500", "delivery_days": "4"}
    client.post("/requisitions/%d/quotations" % req_id, data=payload)
    client.post("/requisitions/%d/quotations" % req_id, data=payload)
    with app.app_context():
        assert Quotation.query.filter_by(requisition_id=req_id).count() == 1


def test_fr13_unique_constraint_at_database_level(app):
    from sqlalchemy.exc import IntegrityError
    req_id = make_requisition(app)
    with app.app_context():
        vendor = Vendor.query.first()
        db.session.add(Quotation(requisition_id=req_id, vendor_id=vendor.id,
                                 amount=Decimal(100), delivery_days=3))
        db.session.commit()
        db.session.add(Quotation(requisition_id=req_id, vendor_id=vendor.id,
                                 amount=Decimal(200), delivery_days=3))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


# ---------------------------------------------------------------- FR-14 statement
def test_fr14_comparative_statement_ranks_and_marks_l1(client, app):
    req_id = make_requisition(app, status="Under review")
    add_quote(app, req_id, vendor_index=0, amount=12000)
    add_quote(app, req_id, vendor_index=1, amount=10000)
    add_quote(app, req_id, vendor_index=2, amount=11000)

    login(client, "officer@campus.test")
    body = client.get("/requisitions/%d" % req_id).get_data(as_text=True)
    assert "L1" in body and "L2" in body and "L3" in body
    assert "10,000" in body
    assert "+" in body and "2,000" in body


# ---------------------------------------------------------------- FR-15 decision
def test_fr15_decision_rules(client, app):
    req_id = make_requisition(app, status="Under review")

    login(client, "officer@campus.test")
    client.post("/requisitions/%d/decision" % req_id,
                data={"decision": "approve", "officer_note": "looks fine"})
    with app.app_context():
        assert db.session.get(Requisition, req_id).status == "Under review"

    client.post("/requisitions/%d/decision" % req_id, data={"decision": "banana"})
    with app.app_context():
        assert db.session.get(Requisition, req_id).status == "Under review"

    client.get("/logout")
    login(client, "approver@campus.test")
    client.post("/requisitions/%d/decision" % req_id,
                data={"decision": "approve", "officer_note": "sanctioned"})
    with app.app_context():
        req = db.session.get(Requisition, req_id)
        assert req.status == "Approved"
        assert req.officer_note == "sanctioned"


# ---------------------------------------------------------------- FR-16 / FR-17
def test_fr16_issue_purchase_order_once(client, app):
    req_id = make_requisition(app, status="Approved")
    quote_id = add_quote(app, req_id, amount=9000)
    login(client, "officer@campus.test")

    client.post("/requisitions/%d/order" % req_id, data={"quotation_id": str(quote_id)})
    with app.app_context():
        orders = PurchaseOrder.query.filter_by(requisition_id=req_id).all()
        assert len(orders) == 1
        assert orders[0].po_number.startswith("PO-")
        assert db.session.get(Requisition, req_id).status == "Ordered"

    client.post("/requisitions/%d/order" % req_id, data={"quotation_id": str(quote_id)})
    with app.app_context():
        assert PurchaseOrder.query.filter_by(requisition_id=req_id).count() == 1


def test_fr17_committed_increases_by_order_amount(client, app):
    before = committed(app)
    req_id = make_requisition(app, status="Approved")
    quote_id = add_quote(app, req_id, amount=9000)
    login(client, "officer@campus.test")
    client.post("/requisitions/%d/order" % req_id, data={"quotation_id": str(quote_id)})
    assert committed(app) == before + 9000


def test_fr17_over_budget_order_refused(client, app):
    before = committed(app)
    req_id = make_requisition(app, status="Approved", cost=2000000)
    quote_id = add_quote(app, req_id, amount=1500000)  # CSE has 12,00,000
    login(client, "officer@campus.test")
    response = client.post("/requisitions/%d/order" % req_id,
                           data={"quotation_id": str(quote_id)}, follow_redirects=True)
    assert b"exceeds" in response.data
    with app.app_context():
        assert PurchaseOrder.query.filter_by(requisition_id=req_id).count() == 0
        assert db.session.get(Requisition, req_id).status == "Approved"
    assert committed(app) == before


# ---------------------------------------------------------------- FR-18 receipt
def test_fr18_goods_receipt_closes_requisition(client, app):
    req_id = make_requisition(app, status="Approved")
    quote_id = add_quote(app, req_id, amount=8000)
    login(client, "officer@campus.test")
    client.post("/requisitions/%d/order" % req_id, data={"quotation_id": str(quote_id)})
    with app.app_context():
        order_id = PurchaseOrder.query.filter_by(requisition_id=req_id).first().id

    client.post("/orders/%d/receive" % order_id)
    with app.app_context():
        order = db.session.get(PurchaseOrder, order_id)
        assert order.status == "Received"
        assert order.received_on is not None
        assert db.session.get(Requisition, req_id).status == "Received"

    client.post("/orders/%d/receive" % order_id)
    with app.app_context():
        assert db.session.get(PurchaseOrder, order_id).status == "Received"


# ---------------------------------------------------------------- FR-19 desk
def test_fr19_desk_shows_counters_and_budget(client, app):
    make_requisition(app, status="Submitted")
    login(client, "officer@campus.test")
    body = client.get("/desk").get_data(as_text=True)
    for label in ("Awaiting review", "Under review", "Approved", "Open orders"):
        assert label in body
    assert "Budget position" in body


# ---------------------------------------------------------------- formatting
def test_money_grouping_is_indian():
    assert indian_group(1234567) == "12,34,567"
    assert indian_group(100000) == "1,00,000"
    assert indian_group(999) == "999"
