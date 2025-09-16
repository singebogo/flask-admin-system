from datetime import datetime

from flask import Blueprint, render_template, request, flash, current_app, redirect, url_for
from flask_login import login_required, current_user
from flask_mail import Message

from ..forms.EmailSettingsForm import EmailSettingsForm
from ..extensions import mail

email_bp = Blueprint('email', __name__, url_prefix='/email')


@email_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def email_settings():
    form = EmailSettingsForm()

    if form.validate_on_submit():
        # Update configuration
        current_app.config['MAIL_SERVER'] = form.mail_server.data
        current_app.config['MAIL_PORT'] = form.mail_port.data
        current_app.config['MAIL_USE_TLS'] = form.mail_use_tls.data
        current_app.config['MAIL_USERNAME'] = form.mail_username.data
        current_app.config['MAIL_PASSWORD'] = form.mail_password.data

        flash('Email settings updated successfully!', 'success')
        return redirect(url_for('email.email_settings'))

    # Pre-populate form with current settings
    form.mail_server.data = current_app.config.get('MAIL_SERVER')
    form.mail_port.data = current_app.config.get('MAIL_PORT', 587)
    form.mail_use_tls.data = current_app.config.get('MAIL_USE_TLS', True)
    form.mail_username.data = current_app.config.get('MAIL_USERNAME')

    return render_template('admin/email/settings.html', form=form)


@email_bp.route('/test', methods=['GET', 'POST'])
@login_required
def test_email():
    test_sent = False
    test_recipient = current_user.email
    test_time = None

    if request.method == 'POST':
        recipient = request.form.get('custom_email') or current_user.email
        try:
            msg = Message(
                subject=f"Test Email from {current_app.config['APP_NAME']}",
                recipients=[recipient],
                body=f"""This is a test email to verify your email settings.

Application: {current_app.config['APP_NAME']}
Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}

If you received this email, your email configuration is working properly.
"""
            )
            mail.send(msg)
            test_sent = True
            test_recipient = recipient
            test_time = datetime.utcnow().strftime('%H:%M:%S')
            flash('Test email sent successfully!', 'success')
        except Exception as e:
            current_app.logger.error(f"Failed to send test email: {str(e)}")
            flash(f'Failed to send test email: {str(e)}', 'danger')

    return render_template('admin/email/test.html',
                           test_sent=test_sent,
                           test_recipient=test_recipient,
                           test_time=test_time)