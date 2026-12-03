"""Data model: seven tables, one per entity in the SRS data dictionary."""
from datetime import date, datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

ROLE_REQUESTER = "requester"
ROLE_OFFICER = "officer"
ROLE_APPROVER = "approver"
ROLE_FINANCE = "finance"
ROLES = (ROLE_REQUESTER, ROLE_OFFICER, ROLE_APPROVER, ROLE_FINANCE)
ROLE_LABELS = {
    ROLE_REQUESTER: "Requester",
    ROLE_OFFICER: "Procurement officer",
    ROLE_APPROVER: "Approver",
    ROLE_FINANCE: "Finance office",
}
STAFF_ROLES = (ROLE_OFFICER, ROLE_APPROVER)

STATUS_SUBMITTED = "Submitted"
STATUS_UNDER_REVIEW = "Under review"
STATUS_APPROVED = "Approved"
STATUS_REJECTED = "Rejected"
STATUS_ORDERED = "Ordered"
STATUS_RECEIVED = "Received"
STATUS_CANCELLED = "Cancelled"

STATUSES = (STATUS_SUBMITTED, STATUS_UNDER_REVIEW, STATUS_APPROVED,
            STATUS_REJECTED, STATUS_ORDERED, STATUS_RECEIVED, STATUS_CANCELLED)

STATUS_CLASSES = {
    STATUS_SUBMITTED: "b-sub",
    STATUS_UNDER_REVIEW: "b-rev",
    STATUS_APPROVED: "b-app",
    STATUS_REJECTED: "b-rej",
    STATUS_ORDERED: "b-ord",
    STATUS_RECEIVED: "b-rec",
    STATUS_CANCELLED: "b-mut",
}

CATEGORIES = ("IT hardware", "Stationery", "Lab equipment", "Furniture",
              "Maintenance", "Software licence", "Other")

VENDOR_ACTIVE = "Active"
VENDOR_BLACKLISTED = "Blacklisted"


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(12), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    budget_annual = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    budget_committed = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    users = db.relationship("User", back_populates="department")
    requisitions = db.relationship("Requisition", back_populates="department")

    @property
    def available(self):
        return float(self.budget_annual or 0) - float(self.budget_committed or 0)

    @property
    def used_pct(self):
        annual = float(self.budget_annual or 0)
        if annual <= 0:
            return 0
        return min(100, round(float(self.budget_committed or 0) * 100 / annual))

    def __repr__(self):
        return "<Department %s>" % self.code


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_REQUESTER)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    department = db.relationship("Department", back_populates="users")

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def role_label(self):
        return ROLE_LABELS.get(self.role, self.role.title())

    @property
    def is_staff(self):
        return self.role in STAFF_ROLES

    def __repr__(self):
        return "<User %s>" % self.email


class Requisition(db.Model):
    __tablename__ = "requisitions"

    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.String(20), unique=True, nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    justification = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False)
    estimated_cost = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    needed_by = db.Column(db.Date)
    status = db.Column(db.String(20), nullable=False, default=STATUS_SUBMITTED)
    officer_note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    requester = db.relationship("User", foreign_keys=[requester_id])
    department = db.relationship("Department", back_populates="requisitions")
    quotations = db.relationship("Quotation", back_populates="requisition",
                                 cascade="all, delete-orphan",
                                 order_by="Quotation.amount")
    purchase_order = db.relationship("PurchaseOrder", back_populates="requisition",
                                     uselist=False, cascade="all, delete-orphan")

    @property
    def badge_class(self):
        return STATUS_CLASSES.get(self.status, "b-mut")

    @property
    def lowest_amount(self):
        return min((q.amount for q in self.quotations), default=None)

    def __repr__(self):
        return "<Requisition %s>" % self.number


class Vendor(db.Model):
    __tablename__ = "vendors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    gstin = db.Column(db.String(15), nullable=False)
    email = db.Column(db.String(160))
    phone = db.Column(db.String(20))
    status = db.Column(db.String(20), nullable=False, default=VENDOR_ACTIVE)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    quotations = db.relationship("Quotation", back_populates="vendor")

    @property
    def is_active(self):
        return self.status == VENDOR_ACTIVE

    @property
    def badge_class(self):
        return "b-app" if self.is_active else "b-rej"

    def __repr__(self):
        return "<Vendor %s>" % self.name


class Quotation(db.Model):
    __tablename__ = "quotations"
    __table_args__ = (
        db.UniqueConstraint("requisition_id", "vendor_id", name="uq_quote_vendor_req"),
        db.CheckConstraint("amount > 0", name="ck_quote_amount_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey("requisitions.id"), nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendors.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    delivery_days = db.Column(db.Integer, nullable=False, default=7)
    note = db.Column(db.Text)
    recorded_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow)

    requisition = db.relationship("Requisition", back_populates="quotations")
    vendor = db.relationship("Vendor", back_populates="quotations")

    def __repr__(self):
        return "<Quotation %s %s>" % (self.requisition_id, self.amount)


class PurchaseOrder(db.Model):
    __tablename__ = "purchase_orders"

    id = db.Column(db.Integer, primary_key=True)
    po_number = db.Column(db.String(24), unique=True, nullable=False)
    requisition_id = db.Column(db.Integer, db.ForeignKey("requisitions.id"),
                               unique=True, nullable=False)
    quotation_id = db.Column(db.Integer, db.ForeignKey("quotations.id"), nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendors.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    issued_on = db.Column(db.Date, default=date.today, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Issued")
    received_on = db.Column(db.Date)

    requisition = db.relationship("Requisition", back_populates="purchase_order")
    quotation = db.relationship("Quotation")
    vendor = db.relationship("Vendor")

    @property
    def badge_class(self):
        return "b-rec" if self.status == "Received" else "b-ord"

    def __repr__(self):
        return "<PurchaseOrder %s>" % self.po_number


def next_requisition_number():
    """REQ-year-sequence, sequence scoped to the current year."""
    year = date.today().year
    prefix = "REQ-%d-" % year
    count = Requisition.query.filter(Requisition.number.like(prefix + "%")).count()
    return "%s%03d" % (prefix, count + 1)
