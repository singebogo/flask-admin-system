from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, BooleanField, SelectField
from wtforms.validators import DataRequired, Length, Optional, ValidationError
from ..models import Menu, Permission


class MenuForm(FlaskForm):
    name = StringField('菜单名称', validators=[
        DataRequired('菜单名称不能为空'),
        Length(1, 50, '菜单名称长度1-50个字符')
    ])

    icon = StringField('菜单图标', validators=[
        Length(0, 50, '图标类名长度不超过50个字符'),
        Optional()
    ])

    url = StringField('菜单链接', validators=[
        DataRequired('菜单链接不能为空'),
        Length(1, 200, '菜单链接长度1-200个字符')
    ])

    order = IntegerField('显示顺序', default=0)

    parent_id = SelectField('父级菜单', coerce=int, default=0)

    required_permission = SelectField('所需权限', coerce=int, default=0)

    is_active = BooleanField('启用菜单', default=True)

    is_system = BooleanField('系统菜单', default=False)

    def validate_name(self, field):
        """验证菜单名称是否唯一"""
        menu = Menu.query.filter_by(name=field.data).first()
        if menu:
            raise ValidationError('菜单名称已存在')

    def validate_url(self, field):
        """验证URL格式"""
        if field.data and not field.data.startswith('/'):
            raise ValidationError('菜单链接必须以 / 开头')

        # 检查URL是否已存在（可选）
        menu = Menu.query.filter_by(url=field.data).first()
        if menu:
            raise ValidationError('菜单链接已存在')