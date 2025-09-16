# app/__init__.py
import os

from flask import Flask

from .extensions import configure_extensions, db, admin
from .config import config, DevelopmentConfig


def create_app(config_name='development'):
    app = Flask(__name__)

    if os.getenv('FLASK_DEBUG') == '1':
        app.config.from_object(DevelopmentConfig)
    else:
        # 加载配置
        app.config.from_object(config[config_name])

    # 初始化扩展
    configure_extensions(app)

    # 注册蓝图
    from .controllers.auth import auth_bp
    from .controllers.admin import admin_bp
    from .controllers.logs import logs_bp
    from .controllers.email_settings import email_bp
    from .api.api import api_bp
    from .controllers.menus import menus_bp
    from .controllers.permission import permission_bp
    from .controllers.notifications import notifications_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(logs_bp)
    app.register_blueprint(email_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(menus_bp)
    app.register_blueprint(permission_bp)
    app.register_blueprint(notifications_bp)

    return app
