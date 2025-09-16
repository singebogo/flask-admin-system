# app/forms.py
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, BooleanField, TextAreaField
from wtforms.validators import DataRequired, Length, Email, ValidationError
from ..models import User

class ProfileForm(FlaskForm):
    username = StringField('用户名', validators=[
        DataRequired('用户名不能为空'),
        Length(3, 20, message='用户名长度3-20个字符')
    ])
    avatar = FileField('头像', validators=[
        FileAllowed(['jpg', 'jpeg', 'png'], '只支持JPEG/PNG格式')
    ])
    email = StringField('邮箱', validators=[
        DataRequired('邮箱不能为空'),
        Email('请输入有效的邮箱地址'),
        Length(1, 120)
    ])
    enable_2fa = BooleanField('启用两步验证')
    verification_code = StringField('验证码', validators=[
        Length(6, 6, '验证码必须是6位数字')
    ])

    current_password = PasswordField('当前密码', validators=[
        Length(0, 128)  # 可选验证
    ])

    new_password = PasswordField('新密码', validators=[
        Length(0, 128, message='密码长度不超过128字符')  # 可选
    ])

    confirm_password = PasswordField('确认密码')

    bio = TextAreaField('个人简介', validators=[
        Length(max=500, message='简介不超过500字')
    ])

    is_public = BooleanField('公开资料')