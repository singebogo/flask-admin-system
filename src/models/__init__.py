import os
import re
from enum import Enum
import pyotp
from bs4 import BeautifulSoup
from flask import current_app, url_for
from markdown import markdown
from sqlalchemy import event
from werkzeug.utils import secure_filename

from ..extensions import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class NotificationType(Enum):
    """通知类型枚举"""
    MESSAGE = 'message'          # 普通消息
    SYSTEM = 'system'            # 系统通知
    TASK = 'task'                # 任务通知
    SECURITY = 'security'        # 安全通知
    COMMENT = 'comment'          # 评论通知
    LIKE = 'like'                # 点赞通知
    FOLLOW = 'follow'            # 关注通知

class NotificationStatus(Enum):
    """通知状态枚举"""
    UNREAD = 'unread'            # 未读
    READ = 'read'                # 已读
    ARCHIVED = 'archived'        # 已归档


class Notification(db.Model):
    """消息通知模型"""
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)  # 通知标题
    content = db.Column(db.Text, nullable=False)  # 通知内容
    notification_type = db.Column(db.String(20), default=NotificationType.MESSAGE.value)
    status = db.Column(db.String(20), default=NotificationStatus.UNREAD.value)
    is_important = db.Column(db.Boolean, default=False)  # 是否重要
    action_url = db.Column(db.String(500))  # 操作链接
    icon = db.Column(db.String(50), default='fas fa-bell')  # 图标
    expires_at = db.Column(db.DateTime)  # 过期时间
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime)  # 阅读时间

    # 关系
    user = db.relationship('User', back_populates='notifications')

    def __repr__(self):
        return f'<Notification {self.title}>'

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'type': self.notification_type,
            'status': self.status,
            'is_important': self.is_important,
            'action_url': self.action_url,
            'icon': self.icon,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'read_at': self.read_at.isoformat() if self.read_at else None,
            'is_expired': self.is_expired(),
            'time_ago': self.get_time_ago()
        }

    def is_expired(self):
        """检查是否过期"""
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False

    def get_time_ago(self):
        """获取相对时间"""
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        delta = now - self.created_at.replace(tzinfo=timezone.utc)

        if delta.days > 0:
            return f"{delta.days}天前"
        elif delta.seconds >= 3600:
            return f"{delta.seconds // 3600}小时前"
        elif delta.seconds >= 60:
            return f"{delta.seconds // 60}分钟前"
        else:
            return "刚刚"

    def mark_as_read(self):
        """标记为已读"""
        if self.status != NotificationStatus.READ.value:
            self.status = NotificationStatus.READ.value
            self.read_at = datetime.utcnow()
            db.session.commit()

    def mark_as_unread(self):
        """标记为未读"""
        self.status = NotificationStatus.UNREAD.value
        self.read_at = None
        db.session.commit()

    def archive(self):
        """归档通知"""
        self.status = NotificationStatus.ARCHIVED.value
        db.session.commit()




# 权限常量
"""
权限值解释（二进制表示）：
    FOLLOW = 1 → 0b00000001 （关注权限）
    COMMENT = 2 → 0b00000010 （评论权限）
    WRITE = 4 → 0b00000100 （写文章权限）
    MODERATE = 8 → 0b00001000 （管理评论/内容权限）
    ADMIN = 16 → 0b00010000 （管理员权限）
"""


class Permission(db.Model):
    __tablename__ = 'permissions'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)  # 权限名称，如 'ADMIN'
    code = db.Column(db.String(100), unique=True, nullable=False)  # 权限代码，如 'system_admin'
    value = db.Column(db.Integer, unique=True, nullable=False)  # 权限值，如 16
    description = db.Column(db.String(200))  # 权限描述
    category = db.Column(db.String(50))  # 权限分类
    is_active = db.Column(db.Boolean, default=True)  # 是否激活
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    roles = db.relationship('Role', secondary='role_permissions',
                            back_populates='permissions')

    def __repr__(self):
        return f'<Permission {self.name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'value': self.value,
            'description': self.description,
            'category': self.category,
            'is_active': self.is_active
        }

    @classmethod
    def get_permission_value(cls, name):
        """通过名称获取权限值"""
        permission = cls.query.filter_by(name=name).first()
        return permission.value if permission else 0

    @classmethod
    def get_permission_name(cls, value):
        """通过值获取权限名称"""
        permission = cls.query.filter_by(value=value).first()
        return permission.name if permission else None

    @staticmethod
    def get_description(permission_name):
        """获取权限描述"""
        permission = Permission.query.filter_by(name=permission_name).first()
        return permission.description if permission else '无描述'

    @staticmethod
    def get_permission_groups():
        """获取权限分组（从数据库动态生成）"""
        groups = {}
        # 从数据库获取权限分组（基于category字段）
        permissions = Permission.query.filter_by(is_active=True).all()

        for permission in permissions:
            if permission.category:
                if permission.category not in groups:
                    groups[permission.category] = []
                groups[permission.category].append({
                    'name': permission.name,
                    'value': permission.value,
                    'description': permission.description
                })

        return groups

    @staticmethod
    def get_permission_group(permission_name):
        """获取权限所属分组"""
        permission = Permission.query.filter_by(name=permission_name).first()
        return permission.category if permission else None

    @classmethod
    def get_all_active(cls):
        """获取所有激活的权限"""
        return cls.query.filter_by(is_active=True).order_by(cls.value).all()

    @classmethod
    def get_all_permission_names(cls):
        """获取所有权限名称"""
        return [perm.name for perm in cls.query.filter_by(is_active=True).all()]

    @classmethod
    def get_permissions_by_category(cls, category):
        """按分类获取权限"""
        return cls.query.filter_by(category=category, is_active=True).all()

    @staticmethod
    def get_by_name(name):
        """通过名称获取权限"""
        return Permission.query.filter_by(name=name).first()

    @staticmethod
    def get_by_value(value):
        """通过值获取权限"""
        return Permission.query.filter_by(value=value).first()

    @staticmethod
    def get_by_code(code):
        """通过代码获取权限"""
        return Permission.query.filter_by(code=code).first()

    @staticmethod
    def get_constant_names():
        """获取所有权限常量名称"""
        return [perm.name for perm in Permission.query.filter_by(is_active=True).all()]

    @staticmethod
    def get_all_by_names(names):
        """获取所有权限常量名称"""
        return [permission for permission in Permission.query.filter(Permission.name.in_(names)).filter_by(is_active=True).all()]


# 菜单-角色关联表
menu_roles = db.Table('menu_roles',
    db.Column('menu_id', db.Integer, db.ForeignKey('menus.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True)
)

class Menu(db.Model):
    __tablename__ = 'menus'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)  # 菜单名称
    icon = db.Column(db.String(50))  # 菜单图标
    url = db.Column(db.String(200))  # 菜单链接
    order = db.Column(db.Integer, default=0)  # 显示顺序
    parent_id = db.Column(db.Integer, db.ForeignKey('menus.id'))  # 父菜单
    required_permission = db.Column(db.Integer, default=0)  # 所需权限
    is_active = db.Column(db.Boolean, default=True)  # 是否激活
    is_system = db.Column(db.Boolean, default=False)  # 是否系统菜单

    # 使用 back_populates 替代 backref
    role_relations = db.relationship('Role', secondary=menu_roles,
                                     back_populates='menu_relations')
    # 定义关系
    children = db.relationship('Menu', backref=db.backref('parent', remote_side=[id]),
                               order_by='Menu.order', lazy='dynamic')

    def __repr__(self):
        return f'<Menu {self.name}>'

    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'name': self.name,
            'icon': self.icon,
            'url': self.url,
            'order': self.order,
            'parent_id': self.parent_id,
            'required_permission': self.required_permission,
            'is_active': self.is_active,
            'is_system': self.is_system,
            'children': [child.to_dict() for child in self.children]
        }

    @classmethod
    def get_menu_tree(cls):
        """获取菜单树结构"""
        menus = cls.query.filter_by(parent_id=None).order_by(cls.order).all()
        return [menu.to_dict() for menu in menus]

    def can_access(self, user):
        """检查用户是否有权限访问此菜单"""
        if self.required_permission == 0:
            return True
        return user.has_permission(self.required_permission)

    def get_children(self):
        """获取所有子菜单"""
        return Menu.query.filter_by(parent_id=self.id).order_by(Menu.order).all()

# 角色-权限多对多关联表
role_permissions = db.Table('role_permissions',
                        db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True),
                        db.Column('permission_id', db.Integer, db.ForeignKey('permissions.id'), primary_key=True),
                        db.Column('granted_at', db.DateTime, default=datetime.utcnow)
                    )

# 角色-用户多对多关联表
user_roles = db.Table('user_roles',
                      db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
                      db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True),
                      db.Column('assigned_at', db.DateTime, default=datetime.utcnow)  # 可选：添加分配时间
                      )


# 角色模型
class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True)
    default = db.Column(db.Boolean, default=False, index=True)
    permissions_bitmask = db.Column(db.Integer) # 权限位掩码（兼容原有系统）
    otp_secret = db.Column(db.String(32))  # 存储密钥
    otp_enabled = db.Column(db.Boolean, default=False)
    is_protected = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 使用 back_populates 保持一致性
    menu_relations = db.relationship('Menu', secondary=menu_roles,
                                     back_populates='role_relations')
    # 多对多关系（关联到User模型）
    users = db.relationship(
        'User',
        secondary=user_roles,
        back_populates='roles',  # 与User模型中的roles对应
        lazy='select'  # 返回查询对象而非自动加载
    )

    permissions = db.relationship(
        'Permission',
        secondary=role_permissions,
        back_populates='roles',
        lazy='dynamic'
    )

    def __init__(self, **kwargs):
        super(Role, self).__init__(**kwargs)
        if self.permissions_bitmask is None:
            self.permissions_bitmask = 0
        if not self.otp_secret:
            self.otp_secret = pyotp.random_base32()  # 生成随机密钥

    def __repr__(self):
        return f'<Role {self.name}>'

    @property
    def accessible_menus(self):
        """获取可访问菜单（属性方式）"""
        return self.menu_relations

    @accessible_menus.setter
    def accessible_menus(self, menus):
        """设置可访问菜单"""
        self.menu_relations = menus

    def can_access_menu(self, menu_name):
        """检查角色是否可以访问特定菜单"""
        menu = Menu.query.filter_by(name=menu_name).first()
        if not menu:
            return False

        # 检查直接关联或权限位
        if menu in self.accessible_menus:
            return True

        if menu.required_permission and self.has_permission(menu.required_permission):
            return True

        return False

    def get_accessible_menus(self):
        """获取角色可访问的所有菜单（包括有权限的子菜单）"""
        accessible_menus = set()

        # 首先获取所有有权限的菜单
        permission_menus = Menu.query.filter(
            Menu.required_permission != 0,
            Menu.required_permission.op('&')(self.permissions_bitmask) == Menu.required_permission
        ).all()

        accessible_menus.update(permission_menus)

        # 添加不需要权限的菜单
        no_permission_menus = Menu.query.filter_by(required_permission=0).all()
        accessible_menus.update(no_permission_menus)

        # 对于每个有权限的菜单，检查其父菜单是否需要添加
        for menu in list(accessible_menus):
            if menu.parent_id:
                # 添加父菜单（即使父菜单需要权限但用户没有）
                parent_menu = Menu.query.get(menu.parent_id)
                if parent_menu and parent_menu not in accessible_menus:
                    # 检查用户是否有父菜单的权限
                    if (parent_menu.required_permission == 0 or
                            (parent_menu.required_permission.op('&')(
                                self.permissions_bitmask) == parent_menu.required_permission)):
                        accessible_menus.add(parent_menu)

        # 确保所有父菜单都被包含
        for menu in list(accessible_menus):
            if menu.parent_id:
                parent_menu = Menu.query.get(menu.parent_id)
                while parent_menu:
                    if parent_menu not in accessible_menus:
                        accessible_menus.add(parent_menu)
                    parent_menu = Menu.query.get(parent_menu.parent_id) if parent_menu.parent_id else None

        return sorted(accessible_menus, key=lambda x: x.order)

    def get_accessible_menu_tree(self):
        """获取可访问的菜单树结构"""
        # 获取所有有权限的菜单项
        accessible_menus = self.get_accessible_menus()

        # 构建菜单树
        menu_tree = []

        # 首先获取所有顶级菜单
        top_level_menus = [m for m in accessible_menus if not m.parent_id]

        for menu in top_level_menus:
            menu_dict = {
                'id': menu.id,
                'name': menu.name,
                'icon': menu.icon,
                'url': menu.url,
                'order': menu.order,
                'children': []
            }

            # 查找子菜单
            children = [m for m in accessible_menus if m.parent_id == menu.id]
            for child in children:
                menu_dict['children'].append({
                    'id': child.id,
                    'name': child.name,
                    'icon': child.icon,
                    'url': child.url,
                    'order': child.order
                })

            # 按order排序子菜单
            menu_dict['children'].sort(key=lambda x: x['order'])
            menu_tree.append(menu_dict)

        # 按order排序顶级菜单
        menu_tree.sort(key=lambda x: x['order'])
        return menu_tree

    def add_permission(self, perm):
        """添加权限"""
        if isinstance(perm, str):
            permission = Permission.get_by_name(perm)
            if permission and not self.has_permission(permission.value):
                self.permissions_bitmask |= permission.value
        elif isinstance(perm, int):
            if not self.has_permission(perm):
                self.permissions_bitmask |= perm
        elif isinstance(perm, Permission):
            if not self.has_permission(perm.value):
                self.permissions_bitmask |= perm.value

    def set_permissions(self, permission_names):
        """通过名称设置权限"""
        self.reset_permissions()
        for name in permission_names:
            self.add_permission(name)

    def get_otp_uri(self):
        """生成OTP配置URI"""
        return pyotp.totp.TOTP(self.otp_secret).provisioning_uri(
            name=self.email,
            issuer_name='Your App Name'
        )

    def generate_otp_backup_codes(self):
        import secrets
        codes = [secrets.randbelow(1_000_000) for _ in range(6)]
        self.otp_backup_codes = ','.join(f"{code:06d}" for code in codes)
        return codes

    def verify_otp(self, token):
        if current_app.config.get('TESTING') or current_app.debug:
            return token == current_app.config['OTP_TEST_CODE']
        return pyotp.TOTP(self.otp_secret).verify(token, valid_window=1)

    def remove_permission(self, perm):
        """移除权限"""
        if isinstance(perm, str):
            permission = Permission.get_by_name(perm)
            if permission and self.has_permission(permission.value):
                self.permissions_bitmask &= ~permission.value
        elif isinstance(perm, int):
            if self.has_permission(perm):
                self.permissions_bitmask &= ~perm
        elif isinstance(perm, Permission):
            if self.has_permission(perm.value):
                self.permissions_bitmask &= ~perm.value

    def reset_permissions(self):
        self.permissions_bitmask = 0

    def has_permission(self, perm):
        """
        检查角色是否拥有指定权限

        Args:
            perm: 可以是权限值(int)、权限名称(str)、权限对象
        """
        # 处理字符串权限名称
        if isinstance(perm, str):
            permission = Permission.get_by_name(perm)
            if permission:
                return self.permissions_bitmask & permission.value == permission.value
            return False

        # 处理权限值
        elif isinstance(perm, int):
            return self.permissions_bitmask & perm == perm

        # 处理 Permission 对象
        elif isinstance(perm, Permission):
            return self.permissions_bitmask & perm.value == perm.value

        else:
            raise ValueError(f"无效权限类型: {type(perm)}")

    def has_all_permissions(self, permissions):
        """检查是否拥有所有指定权限"""
        if not permissions:
            return True

        for perm in permissions:
            if not self.has_permission(perm):
                return False
        return True

    def has_any_permission(self, permissions):
        """检查是否拥有任意指定权限"""
        for perm in permissions:
            if self.has_permission(perm):
                return True
        return False

    @classmethod
    def get_all_permissions(cls):
        """获取所有可用的权限列表（带描述）"""
        permissions = []
        all_perms = Permission.query.filter_by(is_active=True).all()

        for perm in all_perms:
            permissions.append({
                'name': perm.name,
                'value': perm.value,
                'description': perm.description,
                'category': perm.category
            })

        return permissions

    @classmethod
    def get_permission_groups(cls):
        """按权限组获取所有权限"""
        groups = {}
        # 从数据库获取权限分组（基于category字段）
        permissions = Permission.query.filter_by(is_active=True).all()

        for permission in permissions:
            if permission.category:
                if permission.category not in groups:
                    groups[permission.category] = []
                groups[permission.category].append({
                    'name': permission.name,
                    'value': permission.value,
                    'description': permission.description
                })

        return groups

    def get_permissions(self, include_descriptions=False):
        """获取角色拥有的所有权限"""
        permissions = []
        all_perms = Permission.query.filter_by(is_active=True).all()

        for permission in all_perms:
            if self.has_permission(permission.value):
                if include_descriptions:
                    permissions.append({
                        'name': permission.name,
                        'value': permission.value,
                        'description': permission.description,
                        'category': permission.category
                    })
                else:
                    permissions.append(permission.name)

        return permissions

    @classmethod
    def is_permission_constant(cls, name):
        """检查是否为权限常量"""
        if not hasattr(cls, name):
            return False
        value = getattr(cls, name)
        return isinstance(value, int) and name.isupper()

    @classmethod
    def get_all_permission_constants(cls):
        """获取所有权限常量"""
        permissions = {}
        for name in dir(cls):
            if cls.is_permission_constant(name):
                permissions[name] = getattr(cls, name)
        return permissions

    def get_permission_bits(self):
        """返回角色拥有的权限位值列表"""
        bits = []
        all_permissions = Permission.get_all_active()
        for permission in all_permissions:
            perm_value = permission.value
            if isinstance(perm_value, int) and self.has_permission(perm_value):
                bits.append(perm_value)
        return bits

    @property
    def permission_list(self):
        """返回权限名称列表"""
        perms = []
        all_perms = Permission.query.filter_by(is_active=True).all()

        for permission in all_perms:
            if self.has_permission(permission.value):
                perms.append(permission.name)

        return perms

    def get_permission_flags(self):
        """将权限位转换为标志列表"""
        flags = []
        all_perms = Permission.query.filter_by(is_active=True).all()

        for permission in all_perms:
            if self.has_permission(permission.value):
                flags.append(permission.name)

        return flags

    def to_dict(self, include_permissions=False):
        """转换为字典格式，便于API返回"""
        data = {
            'id': self.id,
            'name': self.name,
            'permissions_bitmask': self.permissions_bitmask,
            'permission_list': self.permission_list,
            'otp_enabled': self.otp_enabled,
            'is_protected': self.is_protected,
            'default': self.default,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

        if include_permissions:
            data['permission_details'] = self.get_permissions(include_descriptions=True)

        return data

    def delete(self):
        """受保护角色禁止删除"""
        if self.is_protected:
            raise ValueError("受保护角色不可删除")
        db.session.delete(self)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True)
    avatar = db.Column(db.String(255))  # 存储头像路径
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(500))
    active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    confirmed = db.Column(db.Boolean, default=False)  # 邮箱验证状态
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    otp_secret = db.Column(db.String(32))
    otp_enabled = db.Column(db.Boolean, default=False)
    last_otp_at = db.Column(db.DateTime)
    is_protected = db.Column(db.Boolean, default=False, nullable=False)  # 防止意外删除
    # 多对多关系（关联到Role模型）
    roles = db.relationship(
        'Role',
        secondary=user_roles,
        back_populates='users',  # 与Role模型中的users对应
        lazy='dynamic'  # 返回查询对象而非自动加载
    )

    authored_posts = db.relationship('Post', back_populates='author')

    # 添加通知关系
    notifications = db.relationship('Notification',
                                    back_populates='user',
                                    order_by='Notification.created_at.desc()',
                                    lazy='dynamic')

    def __init__(self, **kwargs):
        roles = kwargs.pop('roles', None)
        is_admin = kwargs.pop('is_admin', False)  # 新增参数判断是否管理员

        super(User, self).__init__(**kwargs)

        # 初始化roles关系
        if not hasattr(self, '_roles'):  # SQLAlchemy内部使用的属性
            self.roles = []

        # 如果传入了roles参数
        if roles is not None:
            if isinstance(roles, (list, set)):
                self.roles.extend(roles)
            else:
                self.roles.append(roles)
        else:
            # 无传入roles
            if self.roles.count() == 0:  # 推荐方式:
                # 授权管理员
                # 默认角色分配逻辑
                if is_admin or self.username == 'admin':
                    admin_role = Role.query.filter_by(name='admin').first()
                    if admin_role:
                        self.roles.append(admin_role)
                else:
                    default_role = Role.query.filter_by(default=True).first()
                    if default_role:
                        self.roles.append(default_role)

        if not self.otp_secret and self.otp_enabled:
            self.otp_secret = pyotp.random_base32()  # 生成随机密钥

    def get_unread_notifications_count(self):
        """获取未读通知数量"""
        return self.notifications.filter_by(
            status=NotificationStatus.UNREAD.value
        ).count()

    def get_recent_notifications(self, limit=10):
        """获取最近的通知"""
        return self.notifications.filter(
            Notification.status != NotificationStatus.ARCHIVED.value
        ).order_by(
            Notification.created_at.desc()
        ).limit(limit).all()

    def add_role(self, role):
        """添加角色"""
        if role not in self.roles:
            self.roles.append(role)

    def remove_role(self, role):
        """移除角色"""
        if role in self.roles:
            self.roles.remove(role)

    def has_role(self, role_name):
        """检查是否拥有指定角色"""
        return any(role.name == role_name for role in self.roles) if self.roles else False

    def can(self, perm):
        """检查用户是否有指定权限"""
        if not hasattr(Role, 'PERMISSIONS'):
            return False

        perm_bit = Permission.get_by_name(perm)
        if perm_bit is None:
            return False

        return any(role.has_permission(perm_bit) for role in self.roles)

    def is_administrator(self):
        if self.is_admin:
            return True
        return self.can(Permission.get_by_name('ADMIN'))

    # 设置密码属性（不存储明文）
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def role_names(self):
        return ", ".join([role.name for role in self.roles])

    def set_avatar(self, file):
        if not file:
            return

        # 确保上传目录存在
        upload_dir = os.path.join(current_app.static_folder, 'uploads/avatars')
        os.makedirs(upload_dir, exist_ok=True)

        # 生成安全文件名
        filename = f"user_{self.id}_{secure_filename(file.filename)}"
        filepath = os.path.join(upload_dir, filename)

        # 保存文件
        file.save(filepath)

        # 更新数据库路径 (相对static的路径)
        self.avatar = f"uploads/avatars/{filename}"

        # 生成缩略图 (可选)
        self._generate_thumbnail(filepath)

    # 在User模型中修改
    def get_avatar_url(self):
        if not self.is_authenticated:  # 处理匿名用户
            return url_for('static', filename='images/default-avatar.jpg')
        return url_for('static', filename=self.avatar) if self.avatar else \
            url_for('static', filename='images/user2-160x160.jpg')

    def get_otp_uri(self):
        """生成OTP配置URI（用于二维码）"""
        return pyotp.totp.TOTP(self.otp_secret).provisioning_uri(
            name=self.email,
            issuer_name=current_app.config['APP_NAME']
        )

    def verify_otp(self, token):
        """验证OTP代码"""
        if not self.otp_enabled:
            return True  # 未启用OTP则直接通过

        # 检查token是否有效
        if not token or not isinstance(token, str) or len(token.strip()) != 6:
            return False

        # 检查是否有OTP密钥
        if not self.otp_secret:
            return False

        try:
            totp = pyotp.TOTP(self.otp_secret)
            # 确保token是字符串且长度为6
            token = token.strip()
            is_valid = totp.verify(token, valid_window=1)  # 允许1个时间窗口偏差

            if is_valid:
                self.last_otp_at = datetime.utcnow()
                # 不要在这里commit，应该在路由中统一commit
                # db.session.commit()

            return is_valid
        except Exception as e:
            current_app.logger.error(f"OTP验证错误: {e}")
            return False

    def generate_otp_backup_codes(self):
        import secrets
        codes = [secrets.randbelow(1_000_000) for _ in range(6)]
        self.otp_backup_codes = ','.join(f"{code:06d}" for code in codes)
        return codes

    def delete(self):
        """受保护用户禁止删除"""
        if self.is_protected:
            raise ValueError("受保护用户不可删除")
        db.session.delete(self)

    def get_accessible_menus(self):
        """获取用户可访问的所有菜单（合并所有角色的权限）"""
        if not self.roles:
            return []

        # 合并所有角色的权限
        total_permissions = 0
        for role in self.roles:
            total_permissions |= role.permissions_bitmask

        accessible_menus = set()

        # 获取所有有权限的菜单
        permission_menus = Menu.query.filter(
            Menu.required_permission != 0,
            Menu.required_permission.op('&')(total_permissions) == Menu.required_permission
        ).all()

        accessible_menus.update(permission_menus)

        # 添加不需要权限的菜单
        no_permission_menus = Menu.query.filter_by(required_permission=0).all()
        accessible_menus.update(no_permission_menus)

        # 对于每个有权限的菜单，检查其父菜单是否需要添加
        for menu in list(accessible_menus):
            if menu.parent_id:
                # 添加父菜单
                parent_menu = Menu.query.get(menu.parent_id)
                if parent_menu and parent_menu not in accessible_menus:
                    # 检查父菜单是否需要权限
                    if parent_menu.required_permission == 0:
                        # 不需要权限的父菜单直接添加
                        accessible_menus.add(parent_menu)
                    else:
                        # 需要权限的父菜单检查用户是否有权限
                        if total_permissions & parent_menu.required_permission == parent_menu.required_permission:
                            accessible_menus.add(parent_menu)

        # 确保所有父菜单都被包含（构建完整的菜单树）
        for menu in list(accessible_menus):
            if menu.parent_id:
                parent_menu = Menu.query.get(menu.parent_id)
                while parent_menu:
                    if parent_menu not in accessible_menus:
                        # 即使父菜单需要权限但用户没有，也要添加（为了菜单结构完整）
                        accessible_menus.add(parent_menu)
                    parent_menu = Menu.query.get(parent_menu.parent_id) if parent_menu.parent_id else None

        return sorted(accessible_menus, key=lambda x: x.order)

    def has_permission(self, permission):
        """检查用户是否有特定权限"""
        if self.is_admin:  # 管理员拥有所有权限
            return True

        total_permissions = 0
        for role in self.roles:
            total_permissions |= role.permissions_bitmask

        return (total_permissions & permission) == permission

    def can_access(self, permission_or_menu):
        """检查用户权限或菜单访问"""
        if isinstance(permission_or_menu, str):
            # 检查菜单访问
            menu = Menu.query.filter_by(name=permission_or_menu).first()
            if menu:
                return any(menu in role.accessible_menus for role in self.roles) or \
                       (menu.required_permission and self.has_permission(menu.required_permission))

        # 检查权限位
        return self.has_permission(permission_or_menu)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    activity_type = db.Column(db.String(50))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 关系定义
    user = db.relationship('User', backref='activities')

    def __repr__(self):
        return f'<Activity {self.activity_type} by {self.user_id}>'


class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    slug = db.Column(db.String(50), unique=True)
    category_posts = db.relationship('Post', back_populates='category')

    def __repr__(self):
        return f'<Category {self.name}>'


# 文章-标签多对多关联表
class PostTag(db.Model):
    __tablename__ = 'posts_tags'
    post_id = db.Column(db.Integer, db.ForeignKey('posts.id'), primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey('tags.id'), primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Tag(db.Model):
    __tablename__ = 'tags'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    slug = db.Column(db.String(50), unique=True)
    posts = db.relationship('Post', secondary='posts_tags', back_populates='tags')

    def __repr__(self):
        return f'<Tag {self.name}>'


class SiteSettings(db.Model):
    __tablename__ = 'site_settings'
    id = db.Column(db.Integer, primary_key=True)
    site_name = db.Column(db.String(100), default='My Site')
    site_url = db.Column(db.String(255))
    description = db.Column(db.Text)
    keywords = db.Column(db.String(255))
    maintenance_mode = db.Column(db.Boolean, default=False)

    @classmethod
    def get_settings(cls):
        return cls.query.first() or cls()


class Post(db.Model):
    __tablename__ = 'posts'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(120), unique=True)
    content = db.Column(db.Text)
    excerpt = db.Column(db.String(300))  # 文章摘要
    is_published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow)
    views = db.Column(db.Integer, default=0)

    # 外键关系
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    category = db.relationship('Category', back_populates='category_posts')
    # Relationship to tags
    tags = db.relationship('Tag', secondary='posts_tags', back_populates='posts')
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    author = db.relationship('User', back_populates='authored_posts')

    def __repr__(self):
        return f'<Post {self.title}>'

    @property
    def html_content(self):
        """Markdown转HTML"""
        return markdown(self.content)

    @property
    def plain_text(self):
        """获取纯文本内容（用于搜索）"""
        soup = BeautifulSoup(self.html_content, 'html.parser')
        return soup.get_text()

    @property
    def word_count(self):
        """计算字数"""
        return len(re.findall(r'\w+', self.plain_text))

    def generate_slug(self):
        """生成SEO友好的URL slug"""
        from slugify import slugify
        self.slug = slugify(f"{self.title}-{datetime.now().strftime('%Y%m%d')}")

    def get_absolute_url(self):
        """获取文章完整URL"""
        return url_for('blog.post_detail', slug=self.slug, _external=True)

    def publish(self):
        """发布文章"""
        self.is_published = True
        self.published_at = datetime.utcnow()

    def unpublish(self):
        """取消发布"""
        self.is_published = False

    def is_recent(self, days=7):
        """是否近期发布"""
        return self.is_published and \
               (datetime.utcnow() - self.published_at).days <= days

    @classmethod
    def get_published_posts(cls):
        """获取已发布文章"""
        return cls.query.filter_by(is_published=True) \
            .order_by(cls.published_at.desc())

    @classmethod
    def get_by_category(cls, category_id):
        """按分类获取文章"""
        return cls.get_published_posts().filter_by(category_id=category_id)

    @classmethod
    def get_by_tag(cls, tag_id):
        """按标签获取文章"""
        return cls.get_published_posts().join(cls.tags) \
            .filter(Tag.id == tag_id)

    @classmethod
    def search(cls, keyword):
        """全文搜索"""
        return cls.query.filter(
            db.or_(
                cls.title.ilike(f'%{keyword}%'),
                cls.content.ilike(f'%{keyword}%')
            )
        )


@event.listens_for(Post, 'before_insert')
@event.listens_for(Post, 'before_update')
def generate_post_slug(mapper, connection, target):
    if not target.slug:
        target.generate_slug()


class Visit(db.Model):
    __tablename__ = 'visits'

    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45))  # 支持IPv6
    user_agent = db.Column(db.Text)
    path = db.Column(db.String(255))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # 关系定义
    user = db.relationship('User', backref='visits')

    @classmethod
    def record_visit(cls, request, user=None):
        """记录访问日志"""
        visit = cls(
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string,
            path=request.path,
            user_id=user.id if user else None
        )
        db.session.add(visit)
        db.session.commit()
        return visit


class FailedLoginAttempt(db.Model):
    __tablename__ = 'failed_login_attempts'
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    username = db.Column(db.String(64), nullable=True, index=True)  # 允许NULL表示仅IP记录
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
