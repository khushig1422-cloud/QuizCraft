"""Authentication forms with server-side validation."""

from flask_wtf import FlaskForm
from sqlalchemy import func
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    ValidationError,
)

from ..models import User


class SignupFormBase(FlaskForm):
    name = StringField(
        "Full name",
        validators=[
            DataRequired(message="Please enter your name."),
            Length(min=2, max=120, message="Your name must be 2-120 characters."),
        ],
    )
    email = StringField(
        "Email address",
        validators=[
            DataRequired(message="Please enter your email."),
            Email(message="Please enter a valid email address."),
            Length(max=255),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Please choose a password."),
            Length(min=8, max=128, message="Use at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[
            DataRequired(message="Please repeat your password."),
            EqualTo("password", message="The two passwords do not match."),
        ],
    )

    def validate_email(self, field):
        email = (field.data or "").strip().lower()
        existing = User.query.filter(func.lower(User.email) == email).first()
        if existing:
            raise ValidationError("An account with this email already exists.")


class StudentSignupForm(SignupFormBase):
    submit = SubmitField("Create student account")


class TeacherSignupForm(SignupFormBase):
    subject = StringField(
        "Subject you teach",
        validators=[Optional(), Length(max=120)],
    )
    school = StringField(
        "School or institution",
        validators=[Optional(), Length(max=160)],
    )
    submit = SubmitField("Apply as a teacher")


class LoginForm(FlaskForm):
    email = StringField(
        "Email address",
        validators=[
            DataRequired(message="Please enter your email."),
            Email(message="Please enter a valid email address."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Please enter your password.")],
    )
    remember = BooleanField("Keep me signed in for 7 days")
    submit = SubmitField("Log in")


class ForgotPasswordForm(FlaskForm):
    email = StringField(
        "Email address",
        validators=[
            DataRequired(message="Please enter your email."),
            Email(message="Please enter a valid email address."),
            Length(max=255),
        ],
    )
    submit = SubmitField("Send reset link")


class ResetPasswordForm(FlaskForm):
    password = PasswordField(
        "New password",
        validators=[
            DataRequired(message="Please choose a new password."),
            Length(min=8, max=128, message="Use at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Please repeat the new password."),
            EqualTo("password", message="The two passwords do not match."),
        ],
    )
    submit = SubmitField("Save new password")
