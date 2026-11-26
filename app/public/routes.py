"""Routes for the public website."""

from flask import current_app, flash, jsonify, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy import text

from ..extensions import db
from ..models import Classroom, ClassroomMember
from . import bp
from .forms import ContactForm


@bp.route("/")
def home():
    return render_template("public/home.html")


@bp.route("/healthz")
def healthz():
    """Lightweight health check used by the hosting platform."""
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - only fails when the DB is down
        current_app.logger.exception("Health check database query failed.")
        return jsonify(status="error"), 503
    return jsonify(status="ok"), 200


@bp.route("/about")
def about():
    return render_template("public/about.html")


@bp.route("/features")
def features():
    return render_template("public/features.html")


@bp.route("/join/<string:code>")
def classroom_invite(code):
    """Show the classroom behind an invitation code or link."""
    classroom = Classroom.query.filter_by(code=code.strip().upper()).first_or_404()

    already_member = False
    if current_user.is_authenticated and current_user.is_student:
        already_member = (
            ClassroomMember.query.filter_by(
                classroom_id=classroom.id, student_id=current_user.id
            ).first()
            is not None
        )

    return render_template(
        "public/classroom_invite.html",
        classroom=classroom,
        already_member=already_member,
    )


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        # Phase 3 will save contact messages in the database.
        # For now we log it and confirm to the visitor.
        current_app.logger.info(
            "Contact message from %s <%s>: %s",
            form.name.data,
            form.email.data,
            form.subject.data,
        )
        flash(
            "Thanks for reaching out! Your message was received and our team will reply soon.",
            "success",
        )
        return redirect(url_for("public.contact"))
    return render_template("public/contact.html", form=form)
