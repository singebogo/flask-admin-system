# app/utils/notifications.py
from datetime import datetime, timedelta
from flask import current_app

from ..models import Notification, NotificationType, NotificationStatus,  db


class NotificationManager:
    """通知管理器"""

    @staticmethod
    def create_notification(user_id, title, content,
                            notification_type=NotificationType.MESSAGE.value,
                            is_important=False, action_url=None, icon=None,
                            expires_in_days=30):
        """创建新通知"""
        try:
            expires_at = None
            if expires_in_days:
                expires_at = datetime.utcnow() + timedelta(days=expires_in_days)

            notification = Notification(
                user_id=user_id,
                title=title,
                content=content,
                notification_type=notification_type,
                is_important=is_important,
                action_url=action_url,
                icon=icon or 'fas fa-bell',
                expires_at=expires_at
            )

            db.session.add(notification)
            db.session.commit()

            # 发送实时通知（如果需要）
            NotificationManager.send_real_time_notification(notification)

            return notification
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"创建通知失败: {e}")
            return None

    @staticmethod
    def send_real_time_notification(notification):
        """发送实时通知（WebSocket或SSE）"""
        # 这里可以实现WebSocket或Server-Sent Events
        # 例如：socketio.emit('new_notification', notification.to_dict(), room=str(notification.user_id))
        pass

    @staticmethod
    def get_user_notifications(user_id, page=1, per_page=20,
                               status=None, notification_type=None):
        """获取用户通知列表"""
        query = Notification.query.filter_by(user_id=user_id)

        if status:
            query = query.filter_by(status=status)
        if notification_type:
            query = query.filter_by(notification_type=notification_type)

        return query.order_by(
            Notification.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)

    @staticmethod
    def mark_all_as_read(user_id):
        """标记所有通知为已读"""
        try:
            notifications = Notification.query.filter_by(
                user_id=user_id,
                status=NotificationStatus.UNREAD.value
            ).all()

            for notification in notifications:
                notification.mark_as_read()

            return len(notifications)
        except Exception as e:
            current_app.logger.error(f"标记所有通知为已读失败: {e}")
            return 0

    @staticmethod
    def delete_expired_notifications():
        """删除过期通知"""
        try:
            expired_count = Notification.query.filter(
                Notification.expires_at < datetime.utcnow()
            ).delete()

            db.session.commit()
            current_app.logger.info(f"删除了 {expired_count} 条过期通知")
            return expired_count
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"删除过期通知失败: {e}")
            return 0

    @staticmethod
    def create_system_notification(user_id, title, content, **kwargs):
        """创建系统通知"""
        return NotificationManager.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.SYSTEM.value,
            icon='fas fa-cog',
            **kwargs
        )

    @staticmethod
    def create_security_notification(user_id, title, content, **kwargs):
        """创建安全通知"""
        return NotificationManager.create_notification(
            user_id=user_id,
            title=title,
            content=content,
            notification_type=NotificationType.SECURITY.value,
            icon='fas fa-shield-alt',
            is_important=True,
            **kwargs
        )


# 常用的通知创建函数
def notify_user_login(user, ip_address, user_agent):
    """用户登录通知"""
    title = "登录通知"
    content = f"您的账户于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} 从 {ip_address} 登录。\n设备信息: {user_agent}"

    return NotificationManager.create_security_notification(
        user_id=user.id,
        title=title,
        content=content
    )


def notify_password_change(user):
    """密码修改通知"""
    title = "密码修改通知"
    content = "您的账户密码已成功修改。如非本人操作，请立即联系管理员。"

    return NotificationManager.create_security_notification(
        user_id=user.id,
        title=title,
        content=content
    )


def notify_new_message(sender, receiver, message_content):
    """新消息通知"""
    title = f"新消息来自 {sender.username}"
    content = message_content[:100] + "..." if len(message_content) > 100 else message_content

    return NotificationManager.create_notification(
        user_id=receiver.id,
        title=title,
        content=content,
        notification_type=NotificationType.MESSAGE.value,
        icon='fas fa-envelope',
        action_url=url_for('messages.conversation', user_id=sender.id)
    )