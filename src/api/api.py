import os
from flask_caching import Cache
import pyotp
import qrcode
import io
import base64
from datetime import datetime, timedelta
from flask import current_app, session, Blueprint, request, render_template, flash, redirect, url_for, jsonify
from flask_login import login_user, current_user, login_required, logout_user
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename
from flask import jsonify, send_file

from ..utils.permissions import export_to_file, export_permissions_config

api_bp = Blueprint('api', __name__, url_prefix='/api')

cache = Cache()

@api_bp.route('/user/menus')
@login_required
@cache.memoize(timeout=3600)
def get_user_menus():
    """获取用户可访问的菜单列表"""
    menus = []
    for menu in current_user.get_accessible_menus():
        menus.append({
            'id': menu.id,
            'name': menu.name,
            'icon': menu.icon,
            'url': menu.url,
            'order': menu.order
        })
    return jsonify(menus)


@api_bp.route('/permissions/export')
@cache.memoize(timeout=3600)
def export_permissions_api():
    """API接口：导出权限配置"""
    format = request.args.get('format', 'json')
    config = export_permissions_config(format)

    if format == 'json':
        return jsonify(config)
    else:
        return config, 200, {'Content-Type': 'text/plain'}


@api_bp.route('/permissions/download')
@cache.memoize(timeout=3600)
def download_permissions():
    """下载权限配置文件"""
    format = request.args.get('format', 'json')
    filename = export_to_file(None, format)

    return send_file(filename, as_attachment=True)