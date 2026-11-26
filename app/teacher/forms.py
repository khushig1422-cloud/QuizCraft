"""Forms used by the teacher workspace."""

from flask_wtf import FlaskForm
from wtforms import (
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, NumberRange, Optional

OPTION_LABELS = ("a", "b", "c", "d")


class ClassroomForm(FlaskForm):
    name = StringField(
        "Classroom name",
        validators=[
            DataRequired(message="Please enter a classroom name."),
            Length(min=2, max=120, message="Use 2-120 characters."),
        ],
    )
    subject = StringField(
        "Subject",
        validators=[Optional(), Length(max=120, message="Use 120 characters or fewer.")],
    )
    grade_level = StringField(
        "Grade / level",
        validators=[Optional(), Length(max=60, message="Use 60 characters or fewer.")],
    )
    description = TextAreaField(
        "Description",
        validators=[
            Optional(),
            Length(max=1000, message="Use 1000 characters or fewer."),
        ],
    )
    submit = SubmitField("Create classroom")


class QuizForm(FlaskForm):
    title = StringField(
        "Quiz title",
        validators=[
            DataRequired(message="Please enter a quiz title."),
            Length(min=2, max=160, message="Use 2-160 characters."),
        ],
    )
    classroom_id = SelectField(
        "Classroom",
        coerce=int,
        validators=[DataRequired(message="Please choose a classroom.")],
    )
    description = TextAreaField(
        "Description",
        validators=[
            Optional(),
            Length(max=2000, message="Use 2000 characters or fewer."),
        ],
    )
    time_limit_minutes = IntegerField(
        "Time limit in minutes (optional)",
        validators=[
            Optional(),
            NumberRange(min=1, max=300, message="Use a time limit between 1 and 300 minutes."),
        ],
    )
    submit = SubmitField("Create quiz")


class QuestionForm(FlaskForm):
    prompt = TextAreaField(
        "Question",
        validators=[
            DataRequired(message="Please enter the question text."),
            Length(min=5, max=2000, message="Use 5-2000 characters."),
        ],
    )
    option_a = StringField(
        "Option A",
        validators=[
            DataRequired(message="Option A is required."),
            Length(max=500, message="Use 500 characters or fewer."),
        ],
    )
    option_b = StringField(
        "Option B",
        validators=[
            DataRequired(message="Option B is required."),
            Length(max=500, message="Use 500 characters or fewer."),
        ],
    )
    option_c = StringField(
        "Option C",
        validators=[
            DataRequired(message="Option C is required."),
            Length(max=500, message="Use 500 characters or fewer."),
        ],
    )
    option_d = StringField(
        "Option D",
        validators=[
            DataRequired(message="Option D is required."),
            Length(max=500, message="Use 500 characters or fewer."),
        ],
    )
    correct_option = SelectField(
        "Correct answer",
        choices=[
            ("a", "Option A"),
            ("b", "Option B"),
            ("c", "Option C"),
            ("d", "Option D"),
        ],
        validators=[DataRequired(message="Please choose the correct answer.")],
    )
    explanation = TextAreaField(
        "Explanation (optional)",
        validators=[
            Optional(),
            Length(max=2000, message="Use 2000 characters or fewer."),
        ],
    )
    submit = SubmitField("Save question")

    def validate(self, extra_validators=None):
        if not super().validate(extra_validators):
            return False

        options = [
            (self.option_a.data or "").strip().lower(),
            (self.option_b.data or "").strip().lower(),
            (self.option_c.data or "").strip().lower(),
            (self.option_d.data or "").strip().lower(),
        ]
        if len(set(options)) != 4:
            self.option_a.errors.append("Each of the four options must be different.")
            return False

        return True
