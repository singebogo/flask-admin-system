# app/services/logger.py
from flask import request
from ..models import ActivityLog, db
from flask_login import current_user

def log_activity(activity_type, details=None):
    """记录用户活动日志"""
    try:
        log = ActivityLog(
            user_id=current_user.id if current_user.is_authenticated else None,
            activity_type=activity_type,
            details=details or str(request.json) if request.is_json else str(request.form),
            ip_address=request.remote_addr
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        #app.logger.error(f"日志记录失败: {str(e)}")