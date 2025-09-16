# app/extensions.py
from flask_caching import Cache
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail
from flask import request
from flask_login import LoginManager, current_user
from flask_admin import Admin
from flask_bootstrap import Bootstrap
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from .cli import register_commands
# from .context_processors import inject_permissions
# from .services.VisitTracker import VisitTracker

# 初始化扩展实例（不绑定应用）
db = SQLAlchemy()
mail = Mail()
cache = Cache(config={'CACHE_TYPE': 'SimpleCache'})
login_manager = LoginManager()
admin = Admin(name='后台管理系统', template_mode='bootstrap3', endpoint='admin-panel')
csrf = CSRFProtect()
bootstrap = Bootstrap()


# 初始化
# visit_tracker = VisitTracker()


# 可选：扩展配置函数


def configure_extensions(app):
    """初始化所有扩展"""
    db.init_app(app)
    migrate = Migrate(app, db)  # 关键初始化
    mail.init_app(app)
    login_manager.init_app(app)
    cache.init_app(app)
    csrf.init_app(app)
    register_commands(app, db)

    # 避免循环导入的关键：在初始化后导入模型
    from . import models
    with app.app_context():
        db.create_all()
        # 初始化角色
        # from .models import Role, Permission
        # Role.insert_roles()
        # 验证初始化结果
        # admin_role = Role.query.filter_by(name='Administrator').first()
        # print(f"Admin permissions: {admin_role.permission_list}")

    admin.init_app(app)

    bootstrap.init_app(app)
    # app.context_processor(inject_permissions)
    # visit_tracker.init_app(app)

    # 登录管理器配置
    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录'
    login_manager.login_message_category = 'warning'
