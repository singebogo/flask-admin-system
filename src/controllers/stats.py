# app/controllers/stats.py
from flask import render_template

from admin import admin_bp, admin_required
from ..models import User

@admin_bp.route('/stats')
@admin_required
def statistics():
    # 获取统计数据
    user_count = User.query.count()
    active_users = User.query.filter_by(active=True).count()

    return render_template('admin/settings/stats.html',
                           user_count=user_count,
                           active_users=active_users)