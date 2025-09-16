# utils/email.py
from flask import render_template, current_app
from flask_mail import Message
from ..extensions import mail
from io import BytesIO
from weasyprint import HTML
import logging
from .stats import get_dashboard_stats


def send_report_email(recipient, time_range='week'):
    """
    发送统计报表邮件
    :param recipient: 收件人邮箱
    :param time_range: 统计时间范围 (week/month/year)
    """
    try:
        # 1. 获取统计数据
        stats = get_dashboard_stats(time_range)

        # 2. 生成PDF
        pdf_buffer = generate_pdf_report(stats)

        # 3. 创建邮件消息
        msg = build_email_message(recipient, stats, pdf_buffer)

        # 4. 发送邮件
        mail.send(msg)
        logging.info(f"报表邮件已发送至 {recipient}")
        return True

    except Exception as e:
        logging.error(f"发送报表邮件失败: {str(e)}", exc_info=True)
        return False


def generate_pdf_report(stats):
    """生成PDF报表到内存缓冲区"""
    html = render_template('admin/email/report_template.html', stats=stats)
    pdf_buffer = BytesIO()
    HTML(string=html).write_pdf(pdf_buffer)
    pdf_buffer.seek(0)
    return pdf_buffer


def build_email_message(recipient, stats, pdf_buffer):
    """构建邮件消息对象"""
    date_str = stats['generated_at'].strftime('%Y-%m-%d')

    msg = Message(
        subject=f"{current_app.config['APP_NAME']} 系统报表 - {date_str}",
        recipients=[recipient],
        sender=current_app.config['MAIL_DEFAULT_SENDER']
    )

    # HTML正文
    msg.html = render_template('admin/email/report_notification.html',
                               stats=stats,
                               recipient=recipient)

    # PDF附件
    msg.attach(
        filename=f"system_report_{date_str}.pdf",
        content_type="application/pdf",
        data=pdf_buffer.getvalue()
    )

    return msg