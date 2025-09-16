# app/views/notifications.py
from flask import Blueprint, jsonify, request, render_template
from flask_login import login_required, current_user
from ..models import Notification, NotificationStatus, db
from ..utils.notifications import NotificationManager

notifications_bp = Blueprint('notifications', __name__, url_prefix='/notifications')


@notifications_bp.route('/index')
@login_required
def list_notifications():
    """通知列表页面"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    notification_type = request.args.get('type')

    notifications = NotificationManager.get_user_notifications(
        current_user.id, page, per_page, status, notification_type
    )

    return render_template('admin/notifications/list.html',
                           notifications=notifications,
                           status=status,
                           notification_type=notification_type)


@notifications_bp.route('/settings')
@login_required
def settings():
    """通知设置页面"""
    return render_template('admin/notifications/settings.html')


@notifications_bp.route('/api/notifications')
@login_required
def get_notifications_api():
    """获取用户通知API"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    status = request.args.get('status')
    notification_type = request.args.get('type')

    # 直接查询数据库获取通知
    query = Notification.query.filter_by(user_id=current_user.id)

    if status:
        query = query.filter_by(status=status)
    if notification_type:
        query = query.filter_by(notification_type=notification_type)

    notifications = query.order_by(
        Notification.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'notifications': [n.to_dict() for n in notifications.items],
        'total': notifications.total,
        'pages': notifications.pages,
        'current_page': page,
        'unread_count': current_user.get_unread_notifications_count()
    })


@notifications_bp.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def mark_as_read(notification_id):
    """标记通知为已读"""
    notification = Notification.query.get_or_404(notification_id)

    # 检查权限
    if notification.user_id != current_user.id:
        return jsonify({'error': '无权操作'}), 403

    notification.mark_as_read()
    db.session.commit()

    return jsonify({
        'message': '标记为已读成功',
        'unread_count': current_user.get_unread_notifications_count()
    })


@notifications_bp.route('/api/notifications/read-all', methods=['POST'])
@login_required
def mark_all_as_read():
    """标记所有通知为已读"""
    try:
        notifications = Notification.query.filter_by(
            user_id=current_user.id,
            status=NotificationStatus.UNREAD.value
        ).all()

        for notification in notifications:
            notification.mark_as_read()

        db.session.commit()

        return jsonify({
            'message': f'已标记 {len(notifications)} 条通知为已读',
            'unread_count': 0
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@notifications_bp.route('/api/notifications/<int:notification_id>', methods=['DELETE'])
@login_required
def delete_notification(notification_id):
    """删除通知"""
    notification = Notification.query.get_or_404(notification_id)

    if notification.user_id != current_user.id:
        return jsonify({'error': '无权操作'}), 403

    db.session.delete(notification)
    db.session.commit()

    return jsonify({'message': '删除成功'})


@notifications_bp.route('/api/notifications/unread-count')
@login_required
def get_unread_count():
    """获取未读通知数量"""
    count = Notification.query.filter_by(
        user_id=current_user.id,
        status=NotificationStatus.UNREAD.value
    ).count()

    return jsonify({
        'count': count
    })


@notifications_bp.route('/api/notifications/unread')
@login_required
def get_unread():
    """获取未读通知"""
    # 获取当前用户的未读通知
    notifications = Notification.query.filter_by(
        user_id=current_user.id,
        status=NotificationStatus.UNREAD.value
    ).order_by(Notification.created_at.desc()).limit(5)

    # 格式化通知数据
    notifications_data = []
    for notification in notifications:
        notifications_data.append({
            'id': notification.id,
            'title': notification.title,
            'content': notification.content,
            'status': notification.status,
            'is_important': notification.is_important,
            'icon': notification.icon,
            'time_ago': notification.get_time_ago(),  # 假设有这个方法
            'created_at': notification.created_at.isoformat()
        })

    return jsonify({
        'notifications': notifications_data,
        'count': len(notifications_data)
    })