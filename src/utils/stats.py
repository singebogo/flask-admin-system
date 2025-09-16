# utils/stats.py
from datetime import datetime, timedelta
from sqlalchemy import func, and_

from ..models import User, Post, Visit
from .system import check_system_status
from ..extensions import db


def get_dashboard_stats(time_range='week'):
    """获取仪表板所需统计数据
    :param time_range: week|month|year
    """
    # 确定时间范围
    if time_range == 'week':
        date_from = datetime.utcnow() - timedelta(days=7)
    elif time_range == 'month':
        date_from = datetime.utcnow() - timedelta(days=30)
    else:  # year
        date_from = datetime.utcnow() - timedelta(days=365)

    # 用户统计
    user_stats = {
        'total': User.query.count(),
        'new': User.query.filter(User.created_at >= date_from).count(),
        'active': User.query.join(User.visits).filter(
            Visit.timestamp >= date_from
        ).group_by(User.id).count()
    }

    # 内容统计
    content_stats = {
        'posts': {
            'total': Post.query.count(),
            'published': Post.query.filter_by(is_published=True).count(),
            'new': Post.query.filter(Post.created_at >= date_from).count()
        }
    }

    # 访问统计
    visit_stats = {
        'total': Visit.query.count(),
        'period': Visit.query.filter(Visit.timestamp >= date_from).count(),
        'by_source': dict(db.session.query(
            func.substr(Visit.user_agent, 1, 50).label('source'),
            func.count(Visit.id)
        ).filter(
            Visit.timestamp >= date_from
        ).group_by(
            'source'
        ).order_by(
            func.count(Visit.id).desc()
        ).limit(5).all())
    }

    # 系统状态
    system_stats = {
        'status': check_system_status(),
        'last_check': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    }

    return {
        'time_range': time_range,
        'date_from': date_from,
        'user_stats': user_stats,
        'content_stats': content_stats,
        'visit_stats': visit_stats,
        'system_stats': system_stats,
        'generated_at': datetime.utcnow()
    }
"""
'comments': {
    'total': Comment.query.count(),
    'approved': Comment.query.filter_by(approved=True).count()
}
"""