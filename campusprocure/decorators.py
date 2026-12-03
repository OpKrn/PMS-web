"""Access control shared by every protected route."""
from functools import wraps

from flask import flash, g, redirect, request, url_for, abort


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Please sign in to continue.", "warn")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    """Allow only the listed roles; the approver holds every officer right."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = g.get("user")
            if user is None:
                flash("Please sign in to continue.", "warn")
                return redirect(url_for("auth.login", next=request.path))
            allowed = set(roles)
            if user.role == "approver":
                allowed.add("approver")
                if "officer" in roles:
                    allowed.add("officer")
            if user.role not in allowed:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def staff_required(view):
    return roles_required("officer", "approver")(view)
