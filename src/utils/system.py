# utils/system.py
import psutil
import requests
from datetime import datetime, timedelta

from flask import current_app
from ..extensions import db


def check_system_status():
    """检查系统健康状态"""
    status = {
        'database': check_database(),
        'memory': check_memory(),
        'disk': check_disk(),
        'api': check_external_api()
    }

    # 综合状态判断
    if all(v == 'ok' for v in status.values()):
        return 'normal'
    return 'warning' if 'error' not in status.values() else 'error'


def check_database():
    """检查数据库连接"""
    try:
        db.session.execute('SELECT 1')
        return 'ok'
    except Exception as e:
        current_app.logger.error(f"Database check failed: {str(e)}")
        return 'error'


def check_memory():
    """检查内存使用"""
    mem = psutil.virtual_memory()
    if mem.percent > 90:
        return 'warning'
    return 'ok'


def check_disk():
    """检查磁盘空间"""
    disk = psutil.disk_usage('/')
    if disk.percent > 90:
        return 'warning'
    return 'ok'


def check_external_api():
    """检查依赖的外部API"""
    try:
        resp = requests.get(
            current_app.config['HEALTH_CHECK_API'],
            timeout=3
        )
        return 'ok' if resp.status_code == 200 else 'error'
    except Exception:
        return 'error'