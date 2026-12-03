"""First-start seeding: three departments, three accounts, three vendors."""
from datetime import date, timedelta
from decimal import Decimal

from .models import (db, Department, User, Vendor, Requisition, Quotation,
                     PurchaseOrder, ROLE_REQUESTER, ROLE_OFFICER, ROLE_APPROVER,
                     STATUS_SUBMITTED, STATUS_UNDER_REVIEW, STATUS_APPROVED,
                     STATUS_RECEIVED, VENDOR_ACTIVE)

DEFAULT_PASSWORD = "campus123"


def demo_password():
    """Set DEMO_PASSWORD in the environment before exposing the app publicly."""
    import os
    return os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD)

DEPARTMENTS = [
    ("CSE", "Computer Science", Decimal("1200000")),
    ("ECE", "Electronics & Communication", Decimal("900000")),
    ("MECH", "Mechanical Engineering", Decimal("800000")),
]

VENDORS = [
    ("Nova Infotech", "IT hardware", "19AAACN1234F1Z5",
     "sales@novainfotech.in", "+91 98300 11223"),
    ("Sunrise Peripherals", "IT hardware", "19AABCS5678G1Z2",
     "orders@sunriseper.in", "+91 98311 44556"),
    ("Metro Systems", "Lab equipment", "19AACCM9012H1Z8",
     "desk@metrosys.co.in", "+91 98322 77889"),
]


def seed_all():
    """Idempotent, and safe when several server workers start at the same moment.

    Every gunicorn worker calls this on boot. The losing worker of a race hits a
    unique constraint or a locked database; that is not an error, the rows are
    already there, so it rolls back and carries on.
    """
    import time

    from sqlalchemy.exc import IntegrityError, OperationalError

    for attempt in range(5):
        try:
            _seed_rows()
            return
        except IntegrityError:
            db.session.rollback()
            return
        except OperationalError:
            db.session.rollback()
            time.sleep(0.4 * (attempt + 1))
    db.session.rollback()


def _seed_rows():
    if Department.query.count() == 0:
        for code, name, budget in DEPARTMENTS:
            db.session.add(Department(code=code, name=name,
                                      budget_annual=budget, budget_committed=0))
        db.session.commit()

    if Vendor.query.count() == 0:
        for name, category, gstin, email, phone in VENDORS:
            db.session.add(Vendor(name=name, category=category, gstin=gstin,
                                  email=email, phone=phone, status=VENDOR_ACTIVE))
        db.session.commit()

    if User.query.count() == 0:
        cse = Department.query.filter_by(code="CSE").first()
        accounts = [
            ("Karan Shaw", "requester@campus.test", ROLE_REQUESTER, cse.id),
            ("R. Banerjee", "officer@campus.test", ROLE_OFFICER, cse.id),
            ("A. Ghosh", "approver@campus.test", ROLE_APPROVER, cse.id),
        ]
        for name, email, role, dept_id in accounts:
            user = User(name=name, email=email, role=role, department_id=dept_id)
            user.set_password(demo_password())
            db.session.add(user)
        db.session.commit()


def seed_demo():
    """Sample requisitions in several states, for a demonstration.

    Guarded and race-safe: a second worker that starts at the same moment sees
    the rows already written and returns instead of failing on a duplicate
    requisition number.
    """
    from sqlalchemy.exc import IntegrityError

    if Requisition.query.count() > 0:
        return
    try:
        _seed_demo_rows()
    except IntegrityError:
        db.session.rollback()


def _seed_demo_rows():
    from .models import next_requisition_number
    cse = Department.query.filter_by(code="CSE").first()
    ece = Department.query.filter_by(code="ECE").first()
    requester = User.query.filter_by(email="requester@campus.test").first()
    officer = User.query.filter_by(email="officer@campus.test").first()
    vendors = Vendor.query.order_by(Vendor.id).all()
    if not (cse and requester and officer and vendors):
        return

    today = date.today()
    samples = [
        ("A4 paper reams x40", "Stationery", 11600, STATUS_RECEIVED, -18),
        ("Projector lamp replacement", "Maintenance", 22000, STATUS_RECEIVED, -14),
        ("Digital multimeter", "Lab equipment", 9800, "Rejected", -11),
        ("Whiteboard markers, box of 50", "Stationery", 3250, STATUS_UNDER_REVIEW, -9),
        ("12 GB RAM modules x8", "IT hardware", 124000, STATUS_APPROVED, -7),
        ("Laser printer toner", "Stationery", 18400, STATUS_SUBMITTED, -3),
    ]
    created = []
    for title, category, cost, status, offset in samples:
        req = Requisition(
            number=next_requisition_number(),
            requester_id=requester.id,
            department_id=cse.id,
            title=title,
            justification="Raised for the department's routine requirement.",
            category=category,
            estimated_cost=Decimal(cost),
            needed_by=today + timedelta(days=20),
            status=status,
        )
        db.session.add(req)
        db.session.flush()
        created.append((req, cost, status))

    for req, cost, status in created:
        if status in (STATUS_UNDER_REVIEW, STATUS_APPROVED):
            for index, vendor in enumerate(vendors[:3]):
                amount = Decimal(int(cost * (1 + index * 0.03)))
                db.session.add(Quotation(requisition_id=req.id, vendor_id=vendor.id,
                                         amount=amount, delivery_days=4 + index * 2,
                                         note="Quotation received by e-mail.",
                                         recorded_by=officer.id))
        if status == STATUS_APPROVED:
            req.officer_note = "Approved against L1."
    db.session.commit()
