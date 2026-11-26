"""Administrator dashboard and teacher approval workflow."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from ..auth.decorators import role_required
from ..extensions import db
from ..models import AccountStatus, TeacherProfile, User, UserRole
from ..models.base import utcnow
from . import bp


@bp.route("/dashboard")
@role_required(UserRole.ADMIN)
def dashboard():
    student_count = User.query.filter_by(role=UserRole.STUDENT).count()
    teacher_count = User.query.filter_by(role=UserRole.TEACHER).count()
    pending_count = User.query.filter_by(
        role=UserRole.TEACHER, status=AccountStatus.PENDING
    ).count()
    active_teacher_count = User.query.filter_by(
        role=UserRole.TEACHER, status=AccountStatus.ACTIVE
    ).count()

    pending_teachers = (
        User.query.filter_by(role=UserRole.TEACHER, status=AccountStatus.PENDING)
        .order_by(User.created_at.asc())
        .limit(5)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        user=current_user,
        student_count=student_count,
        teacher_count=teacher_count,
        pending_count=pending_count,
        active_teacher_count=active_teacher_count,
        pending_teachers=pending_teachers,
    )


@bp.route("/teachers")
@role_required(UserRole.ADMIN)
def teachers():
    status = (request.args.get("status") or "pending").lower()
    allowed = {
        AccountStatus.PENDING,
        AccountStatus.ACTIVE,
        AccountStatus.REJECTED,
        AccountStatus.INACTIVE,
    }

    query = User.query.filter(User.role == UserRole.TEACHER)
    if status in allowed:
        query = query.filter(User.status == status)
    else:
        status = "all"

    teacher_list = query.order_by(User.created_at.desc()).all()

    counts = dict(
        db.session.query(User.status, func.count(User.id))
        .filter(User.role == UserRole.TEACHER)
        .group_by(User.status)
        .all()
    )

    return render_template(
        "admin/teachers.html",
        teachers=teacher_list,
        active_filter=status,
        counts=counts,
    )


@bp.route("/teachers/<int:user_id>/approve", methods=["POST"])
@role_required(UserRole.ADMIN)
def approve_teacher(user_id):
    teacher = db.session.get(User, user_id)
    if teacher is None or teacher.role != UserRole.TEACHER:
        abort(404)

    if teacher.status == AccountStatus.ACTIVE:
        flash(f"{teacher.name} is already approved.", "info")
        return redirect(url_for("admin.teachers", status=AccountStatus.ACTIVE))

    if teacher.status != AccountStatus.PENDING:
        flash("Only pending teacher applications can be approved.", "warning")
        return redirect(url_for("admin.teachers"))

    teacher.status = AccountStatus.ACTIVE
    profile = teacher.teacher_profile
    if profile is None:
        profile = TeacherProfile(user=teacher)
        db.session.add(profile)
    profile.approved_at = utcnow()
    profile.approved_by_id = current_user.id
    profile.approval_note = None

    db.session.commit()
    flash(f"Teacher approved: {teacher.name} can now log in.", "success")
    return redirect(url_for("admin.teachers", status=AccountStatus.PENDING))


@bp.route("/teachers/<int:user_id>/reject", methods=["POST"])
@role_required(UserRole.ADMIN)
def reject_teacher(user_id):
    teacher = db.session.get(User, user_id)
    if teacher is None or teacher.role != UserRole.TEACHER:
        abort(404)

    if teacher.status != AccountStatus.PENDING:
        flash("Only pending teacher applications can be rejected.", "warning")
        return redirect(url_for("admin.teachers"))

    reason = (request.form.get("reason") or "").strip()
    if len(reason) > 500:
        flash("The rejection reason must be 500 characters or fewer.", "danger")
        return redirect(url_for("admin.teachers"))

    teacher.status = AccountStatus.REJECTED
    if teacher.teacher_profile is not None:
        teacher.teacher_profile.approval_note = reason or None

    db.session.commit()
    flash(f"Teacher application rejected: {teacher.name}.", "info")
    return redirect(url_for("admin.teachers", status=AccountStatus.REJECTED))
