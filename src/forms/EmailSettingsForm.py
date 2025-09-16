from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, BooleanField, PasswordField
from wtforms.validators import DataRequired, Email, Optional

class EmailSettingsForm(FlaskForm):
    mail_server = StringField('SMTP Server', validators=[DataRequired()])
    mail_port = IntegerField('SMTP Port', default=587, validators=[DataRequired()])
    mail_use_tls = BooleanField('Use TLS', default=True)
    mail_username = StringField('Email Username', validators=[DataRequired(), Email()])
    mail_password = PasswordField('Email Password', validators=[Optional()])