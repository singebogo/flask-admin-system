# app/decorators.py
from functools import wraps
from flask import abort, current_app
from flask_login import current_user
from .models import Permission
# decorators.py
from functools import wraps


def permission_required(permission_name_or_value):
    """
    检查用户是否拥有指定权限的装饰器

    Args:
        permission_name_or_value: 权限名称(str)或权限值(int)
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 确保在应用上下文中运行
            if not current_app or not hasattr(current_app, 'extensions'):
                abort(500, "应用未正确初始化")

            # 获取权限值
            if isinstance(permission_name_or_value, str):
                # 在请求上下文中查询权限值
                permission = Permission.get_by_name(permission_name_or_value)
                if not permission:
                    abort(500, f"权限 '{permission_name_or_value}' 不存在")
                required_permission = permission.value
            else:
                required_permission = permission_name_or_value

            # 检查用户权限
            if not current_user.is_authenticated:
                abort(403)
            if not current_user.has_permission(required_permission):
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    """需要管理员权限的装饰器"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 在运行时检查权限
        return permission_required('ADMIN')(f)(*args, **kwargs)

    return decorated_function


def menu_required(menu_name):
    """检查用户是否有菜单访问权限"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.can_access(menu_name):
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator
