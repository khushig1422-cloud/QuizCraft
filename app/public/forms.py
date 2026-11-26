"""Form definitions for the public pages.

Flask-WTF gives us automatic CSRF protection, server-side validation
and safe rendering.
"""

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length


class ContactForm(FlaskForm):
    name = StringField(
        "Your name",
        validators=[DataRequired(message="Please enter your name."), Length(max=120)],
    )
    email = StringField(
        "Email address",
        validators=[
            DataRequired(message="Please enter your email."),
            Email(message="Please enter a valid email address."),
            Length(max=255),
        ],
    )
    subject = StringField(
        "Subject",
        validators=[DataRequired(message="Please add a subject."), Length(max=200)],
    )
    message = TextAreaField(
        "Message",
        validators=[
            DataRequired(message="Please write a message."),
            Length(min=10, max=5000, message="Your message must be 10-5000 characters."),
        ],
    )
    submit = SubmitField("Send message")
