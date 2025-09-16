from apscheduler.schedulers.background import BackgroundScheduler
from ..utils.notifications import NotificationManager


def init_notification_tasks(app):
    """初始化通知相关定时任务"""
    scheduler = BackgroundScheduler()

    @scheduler.scheduled_job('cron', hour=2, minute=0)  # 每天凌晨2点执行
    def cleanup_expired_notifications():
        with app.app_context():
            count = NotificationManager.delete_expired_notifications()
            app.logger.info(f'清理了 {count} 条过期通知')

    scheduler.start()