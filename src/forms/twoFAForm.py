# app/forms.py
from flask_wtf import FlaskForm
from wtforms import StringField, validators, SubmitField
from wtforms.validators import DataRequired, Length, Regexp

class Enable2FAForm(FlaskForm):
    token = StringField('验证码', validators=[
        validators.DataRequired(),
        validators.Length(min=6, max=6)
    ])


class Verify2FAForm(FlaskForm):
    otp_code = StringField('双重验证码', validators=[
        DataRequired(message='验证码不能为空'),
        Length(min=6, max=6, message='验证码必须是6位数字'),
        Regexp(r'^\d{6}$', message='验证码必须是6位数字')
    ])
    submit = SubmitField('验证')

class Setup2FAForm(FlaskForm):
    otp_code = StringField('验证码', validators=[
        DataRequired(message='请输入验证码'),
        Length(min=6, max=6, message='验证码必须是6位数字'),
        Regexp(r'^\d{6}$', message='验证码必须是数字')
    ])
    submit = SubmitField('启用双重认证')