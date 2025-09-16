# app/auth/routes.py
import os

import pyotp
import qrcode
import io
import base64
from datetime import datetime, timedelta
from flask import current_app, session, Blueprint, request, render_template, flash, redirect, url_for, jsonify
from flask_login import login_user, current_user, login_required, logout_user
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

from ..forms.profileForm import ProfileForm
from ..forms.twoFAForm import Enable2FAForm, Verify2FAForm, Setup2FAForm
from ..forms.loginForm import LoginForm
from ..extensions import db, cache
from ..models import User, Role
from ..services.logger import log_activity
from ..forms.loginForm import ConfirmPasswordForm
from ..forms.RegistrationForm import RegistrationForm

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')



limiter = Limiter(
    key_func=get_remote_address,
    app=current_app,
    # 使用Flask-Limiter提供的标准方法
    default_limits=["200 per day", "50 per hour"]
)


def get_failed_attempts(ip_address, username=None):
    """获取指定IP/用户的登录失败次数"""
    # 生成缓存键
    cache_key = f'login_failures:{ip_address}:{username}' if username else f'login_failures:{ip_address}'

    # 尝试从缓存获取
    attempts = cache.get(cache_key)
    if attempts is not None:
        return attempts

    # 缓存未命中，查询数据库
    from ..models import FailedLoginAttempt  # 避免循环导入

    # 计算时间窗口（最近15分钟）
    time_window = current_app.config.get('LOGIN_FAILURE_WINDOW', 900)  # 默认15分钟
    cutoff_time = datetime.utcnow() - timedelta(seconds=time_window)

    # 构建查询
    query = FailedLoginAttempt.query.filter(
        FailedLoginAttempt.timestamp >= cutoff_time,
        FailedLoginAttempt.ip_address == ip_address
    )

    if username:
        query = query.filter(FailedLoginAttempt.username == username)

    attempts = query.count()

    # 写入缓存（设置与时间窗口相同的过期时间）
    cache.set(cache_key, attempts, timeout=time_window)

    return attempts


def record_failed_attempt(ip_address, username=None):
    """记录登录失败尝试"""
    from ..models import FailedLoginAttempt, db

    # 记录到数据库
    attempt = FailedLoginAttempt(
        ip_address=ip_address,
        username=username
    )
    db.session.add(attempt)
    db.session.commit()

    # 更新缓存
    cache_key = f'login_failures:{ip_address}:{username}' if username else f'login_failures:{ip_address}'
    current_attempts = cache.get(cache_key) or 0
    time_window = current_app.config.get('LOGIN_FAILURE_WINDOW', 900)
    cache.set(cache_key, current_attempts + 1, timeout=time_window)

    return current_attempts + 1

def reset_failed_attempts(ip_address, username=None):
    """重置登录失败计数"""
    from ..models import FailedLoginAttempt, db

    # 删除数据库记录
    query = FailedLoginAttempt.query.filter_by(ip_address=ip_address)
    if username:
        query = query.filter_by(username=username)
    query.delete()

    db.session.commit()

    # 清除缓存
    cache_key = f'login_failures:{ip_address}:{username}' if username else f'login_failures:{ip_address}'
    cache.delete(cache_key)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    try:
        form = RegistrationForm()
        if form.validate_on_submit():
            # Check if user exists
            if User.query.filter_by(email=form.email.data).first():
                flash('Email already registered', 'danger')
                return render_template('admin/users/register.html', form=form)

            # 获取默认角色
            # default_role = Role.query.filter_by(is_default=True).first()
            # if not default_role:
            #     # 如果默认角色不存在，创建它
            #     default_role = Role(name="User", is_default=True)
            #     db.session.add(default_role)
            #     db.session.commit()

            # Create new user
            # user = User(
            #     username=form.username.data,
            #     email=form.email.data,
            #     password=form.password.data
            # )
            user = User()
            user.__init__(
                username=form.username.data,
                email=form.email.data,
                password=form.password.data
            )
            db.session.add(user)
            db.session.commit()

            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))

        return render_template('admin/users/register.html', form=form)

    except Exception as e:
        db.session.rollback()
        flash('An error occurred during registration', 'danger')
        return render_template('admin/users/register.html', form=form)


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    user = User.query.filter_by(email=request.form['email']).first()
    if user:
        user.password = request.form['new_password']  # 自动哈希
        db.session.commit()

@auth_bp.after_request
def add_security_headers(response):
    if request.endpoint == 'auth.logout':
        response.headers['Cache-Control'] = 'no-store, max-age=0'
        response.headers['Pragma'] = 'no-cache'
    return response

@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login'))

    # 记录注销日志
    current_app.logger.info(f"用户 {current_user.id} 退出登录")

    # 清除用户会话
    logout_user()

    # 安全措施：清除服务器端会话
    session.clear()

    # 响应处理
    # if request.method == 'POST' or request.accept_mimetypes.accept_json:
    #     return jsonify({'status': 'success', 'message': 'Logged out'}), 200

    flash('您已安全退出登录', 'success')
    return redirect(url_for('auth.login'))

@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute", error_message="尝试次数过多，请稍后再试")
def login():
    form = LoginForm()
    # 获取客户端IP
    ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ',' in ip_address:
        ip_address = ip_address.split(',')[0].strip()
    # 获取失败次数并决定是否显示验证码
    failed_attempts = get_failed_attempts(ip_address)
    form.show_captcha = failed_attempts >= current_app.config['LOGIN_FAILURE_THRESHOLD']

    if form.validate_on_submit():
        if form.show_captcha and not form.captcha.validate(form):
            flash('验证码错误')
            return redirect(url_for('auth.login'))
        # 安全获取字段值
        login_credential = form.username_or_email.data if hasattr(form, 'username_or_email') else form.email.data
        if not login_credential:
            flash('请输入登录凭证', 'danger')
            return render_template('auth/login.html', form=form)
        # user = User.query.filter_by(email=form.email.data).first()
        # 查询用户（同时匹配用户名和邮箱）
        user = User.query.filter(
            (User.username == login_credential) |
            (User.email == login_credential)
        ).first()
        if user and user.verify_password(form.password.data):
            if user.otp_enabled:
                session['user_id'] = user.id  # 暂存用户ID
                session['pre_2fa_user_id'] = user.id  # 暂存用户ID
                return redirect(url_for('auth.verify_2fa'))  # 跳转2FA验证
            reset_failed_attempts(ip_address, user.username)
            login_user(user, form.remember_me.data)
            return redirect(url_for('admin.dashboard'))
        flash('无效的用户名或密码', 'danger')

    return render_template('admin/login.html', form=form)


@auth_bp.route('/update-profile', methods=['POST'])
def update_profile():
    form = ProfileForm()
    if form.validate():
        current_user.update_profile(form.data)
        log_activity(
            activity_type='profile_update',
            details=f"更新了个人资料: {form.username.data}"
        )
        flash('资料更新成功')
    return redirect(url_for('user.profile'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm(obj=current_user)  # 自动填充当前用户数据

    if form.validate_on_submit():
        try:
            # 基本字段更新
            current_user.username = form.username.data
            current_user.email = form.email.data
            current_user.bio = form.bio.data
            current_user.is_public = form.is_public.data
            if form.avatar.data:
                current_user.set_avatar(form.avatar.data)

            # 密码修改逻辑
            if form.new_password.data:
                if not current_user.verify_password(form.current_password.data):
                    flash('当前密码错误', 'danger')
                    return redirect(url_for('auth.profile'))
                current_user.password = form.new_password.data

            # 在视图函数中
            if form.avatar.data:
                filename = secure_filename(form.avatar.data.filename)
                avatar_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                form.avatar.data.save(avatar_path)
                current_user.avatar_url = url_for('static', filename=f'uploads/{filename}')
            # 在视图函数中
            if form.enable_2fa.data:
                if not verify_otp(current_user.secret_key, form.verification_code.data):
                    flash('验证码错误', 'danger')
                else:
                    current_user.two_factor_enabled = True

            db.session.commit()
            flash('资料更新成功', 'success')
            return redirect(url_for('user.profile'))

        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')

    return render_template('/admin/users/profile.html', form=form)


def verify_otp(secret_key, user_provided_code, window=1):
    try:
        if not secret_key or not user_provided_code:
            return False

        # Remove any whitespace from the code
        user_provided_code = user_provided_code.strip()

        # Verify the code
        totp = pyotp.TOTP(secret_key)
        return totp.verify(user_provided_code, valid_window=window)
    except Exception as e:
        # Log the error if needed
        # logger.error(f"OTP verification failed: {str(e)}")
        return False


@auth_bp.route('/enable-2fa', methods=['GET', 'POST'])
@login_required
def enable_2fa():
    form = Enable2FAForm()

    if form.validate_on_submit():
        if current_user.verify_otp(form.token.data):
            current_user.otp_enabled = True
            db.session.commit()
            flash('两步验证已启用', 'success')
            return redirect(url_for('user.settings'))
        else:
            flash('验证码错误', 'danger')

    # 生成二维码图片
    uri = current_user.get_otp_uri()
    img = qrcode.make(uri)
    buffer = io.BytesIO()
    img.save(buffer)
    qr_code = base64.b64encode(buffer.getvalue()).decode()

    return render_template('admin/enable_2fa.html', form=form, qr_code=qr_code)


@auth_bp.route('/verify-2fa', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def verify_2fa():
    if 'user_id' not in session:  # 需要先通过基础认证
        return redirect(url_for('auth.login'))

    user = User.query.get(session['user_id'])
    if not user:
        flash('用户不存在', 'danger')
        return redirect(url_for('auth.login'))

    form = Verify2FAForm()

    if form.validate_on_submit():
        # 确保otp_code字段存在且不为空
        otp_code = form.otp_code.data
        if not otp_code or len(otp_code.strip()) != 6:
            flash('验证码必须是6位数字', 'danger')
            return render_template('admin/verify_2fa.html', form=form)

        if user.verify_otp(otp_code.strip()):
            login_user(user)
            # 清除session中的临时用户ID
            session.pop('user_id', None)
            db.session.commit()  # 在这里统一提交
            flash('登录成功', 'success')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('验证码错误或已过期', 'danger')

    return render_template('admin/verify_2fa.html', form=form)


@auth_bp.route('/disable-2fa', methods=['POST'])
@login_required
def disable_2fa():
    form = ConfirmPasswordForm()

    if form.validate_on_submit():
        if current_user.verify_password(form.password.data):
            current_user.otp_enabled = False
            db.session.commit()
            flash('两步验证已禁用', 'success')
        else:
            flash('密码错误', 'danger')

    return redirect(url_for('account.security'))


@auth_bp.route('/setup-2fa', methods=['GET', 'POST'])
@login_required  # 确保这个装饰器存在
def setup_2fa():
    # 检查用户是否登录
    if not current_user.is_authenticated:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login'))

    form = Setup2FAForm()

    # 确保用户有OTP密钥
    if not current_user.otp_secret:
        current_user.otp_secret = pyotp.random_base32()
        db.session.commit()

    # 生成二维码URL
    otp_uri = pyotp.totp.TOTP(current_user.otp_secret).provisioning_uri(
        name=current_user.email or current_user.username,
        issuer_name=current_app.config.get('APP_NAME', 'MyApp')
    )

    # 生成二维码图片URL（使用Google Charts API）
    qr_code_url = f"https://chart.googleapis.com/chart?chs=200x200&chld=M|0&cht=qr&chl={otp_uri}"

    if form.validate_on_submit():
        otp_code = form.otp_code.data.strip()

        if current_user.verify_otp(otp_code):
            current_user.otp_enabled = True
            db.session.commit()
            flash('双重认证已成功启用', 'success')
            return redirect(url_for('auth.profile'))
        else:
            flash('验证码错误，请重试', 'danger')

    return render_template('admin/setup_2fa.html',
                           form=form,
                           qr_code_url=qr_code_url,
                           secret=current_user.otp_secret)