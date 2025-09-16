# app/forms.py
from flask import current_app
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash
from wtforms import StringField, PasswordField, BooleanField, SelectField, IntegerField, validators, SubmitField
from wtforms.validators import DataRequired, Length, Email, ValidationError, Optional, Regexp
from flask_wtf.recaptcha import RecaptchaField
from flask_login import current_user


class LoginForm(FlaskForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.email = None
        self._show_captcha  = current_app.config.get('RECAPTCHA_ENABLED', False)
        print(self._show_captcha )

    username_or_email = StringField('用户名/邮箱', validators=[
        DataRequired('请输入用户名或邮箱'),
        Length(3, 64)
    ])
    password = PasswordField('密码', validators=[
        DataRequired('请输入密码'),
        Length(6, 128)
    ])
    remember_me = BooleanField('保持登录状态')
    captcha = RecaptchaField()  # 需要配置RECAPTCHA_PUBLIC_KEY和RECAPTCHA_PRIVATE_KEY

    @property
    def show_captcha(self):
        """控制是否显示验证码的属性"""
        return self._show_captcha

    @show_captcha.setter
    def show_captcha(self, value):
        """设置是否显示验证码"""
        self._show_captcha = value
        # 动态调整验证码的必填验证
        if value:
            self.captcha.validators = [DataRequired('请完成验证码验证')]
        else:
            self.captcha.validators = []


class AddUserForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(2, 20)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    password = PasswordField('密码', validators=[DataRequired(), Length(6, 20)])
    role = SelectField('角色', coerce=int, validators=[DataRequired()])
    submit = SubmitField('添加用户')

class EditUserForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(2, 20)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    password = PasswordField('密码', validators=[Optional(), Length(6, 20)])
    role = SelectField('角色', coerce=int, validators=[DataRequired()])
    submit = SubmitField('更新用户')

from wtforms import StringField, TextAreaField, BooleanField
from wtforms.validators import DataRequired, URL


class SiteSettingsForm(FlaskForm):
    site_name = StringField('站点名称', validators=[DataRequired()])
    site_url = StringField('站点URL', validators=[DataRequired(), URL()])
    description = TextAreaField('站点描述')
    keywords = StringField('关键词')
    maintenance_mode = BooleanField('维护模式')


class EmailSettingsForm(FlaskForm):
    mail_server = StringField('SMTP服务器', validators=[DataRequired()])
    mail_port = IntegerField('端口', validators=[DataRequired()])
    mail_use_tls = BooleanField('使用TLS')
    mail_use_ssl = BooleanField('使用SSL')
    mail_username = StringField('用户名')
    mail_password = PasswordField('密码')
    mail_default_sender = StringField('默认发件人', validators=[Email()])


class VerifyOTPForm(FlaskForm):
    otp_code = StringField('验证码', validators=[
        validators.DataRequired(),
        validators.Length(min=6, max=6, message="验证码必须是6位数字")
    ])

    def validate_otp_code(self, field):
        if not current_user.verify_otp(field.data):
            raise validators.ValidationError('无效的验证码')



class ConfirmPasswordForm(FlaskForm):
    password = PasswordField('Current Password', validators=[
        DataRequired(message="Password is required")
    ])
    submit = SubmitField('Confirm')

    def validate_password(self, field):
        if not check_password_hash(current_user.password_hash, field.data):
            raise ValidationError('Incorrect password')


class RoleForm(FlaskForm):
    name = StringField('角色名称', validators=[DataRequired(), Length(2, 50)])
    default = BooleanField('默认角色')
    is_protected = BooleanField('受保护角色')
    submit = SubmitField('创建角色')