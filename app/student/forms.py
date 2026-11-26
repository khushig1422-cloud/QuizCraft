"""Forms used by the student workspace."""

from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import (
    DataRequired,
    EqualTo,
    Length,
    Optional,
    ValidationError,
)


class JoinClassroomForm(FlaskForm):
    code = StringField(
        "Classroom code",
        validators=[
            DataRequired(message="Enter the classroom code."),
            Length(min=4, max=12, message="Codes are 4-12 characters long."),
        ],
    )
    submit = SubmitField("Join classroom")


class ProfileForm(FlaskForm):
    name = StringField(
        "Full name",
        validators=[
            DataRequired(message="Please enter your name."),
            Length(min=2, max=120, message="Use 2-120 characters."),
        ],
    )
    school = StringField(
        "School",
        validators=[Optional(), Length(max=160, message="Use 160 characters or fewer.")],
    )
    grade_level = StringField(
        "Grade / level",
        validators=[Optional(), Length(max=60, message="Use 60 characters or fewer.")],
    )
    current_password = PasswordField(
        "Current password",
        validators=[Optional()],
    )
    new_password = PasswordField(
        "New password",
        validators=[
            Optional(),
            Length(min=8, message="Use at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[
            Optional(),
            EqualTo("new_password", message="The new passwords do not match."),
        ],
    )
    submit = SubmitField("Save profile")

    def validate_current_password(self, field):
        if self.new_password.data and not current_user.check_password(
            field.data or ""
        ):
            raise ValidationError("Your current password is not correct.")
