# tasks.py
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from flask import current_app

from .src.utils.backup import create_backup
from .src.utils.email import send_report_email

def init_scheduler(app):
    scheduler = BackgroundScheduler()

    @scheduler.scheduled_job('cron', hour=3)
    def auto_backup():
        with app.app_context():
            create_backup()

    @scheduler.scheduled_job('cron', day_of_week='mon', hour=8)
    def weekly_report():
        with app.app_context():
            send_report_email(app.config['ADMIN_EMAIL'])

    @scheduler.scheduled_job('interval', hours=1)
    def cleanup_failed_logins():
        """每小时清理过期的失败记录"""
        with current_app.app_context():
            from src.models import FailedLoginAttempt, db
            window = current_app.config['LOGIN_FAILURE_WINDOW']
            cutoff = datetime.utcnow() - timedelta(seconds=window)
            FailedLoginAttempt.query.filter(
                FailedLoginAttempt.timestamp < cutoff
            ).delete()
            db.session.commit()

    scheduler.start()



# from celery import Celery
# from flask import current_app
#
# celery = Celery(__name__, broker=Config.CELERY_BROKER_URL)
#
# @celery.task(bind=True)
# def send_report_email_task(self, recipient, time_range='week'):
#     with current_app.app_context():
#         from .utils.email import send_report_email
#         return send_report_email(recipient, time_range)