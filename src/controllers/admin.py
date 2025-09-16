# app/controllers/admin.py
from datetime import datetime, timedelta
import os
from math import ceil
import psutil
from sqlalchemy import func
from flask import Blueprint, render_template, request, flash, redirect, url_for, send_file, make_response, jsonify, \
    current_app, abort
from flask_login import login_required, current_user
from werkzeug.exceptions import Forbidden

from ..utils.backup import create_backup
from ..utils.system import check_system_status
from ..utils.stats import get_dashboard_stats
from ..decorators import admin_required
from ..models import User, Role, SiteSettings, Category, Tag, Post, ActivityLog, Visit, Permission
from ..forms.loginForm import AddUserForm, SiteSettingsForm, EditUserForm, RoleForm
from ..extensions import db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/')
@admin_bp.route('/dashboard')
@admin_bp.route('/index')
@login_required
def dashboard():
    # 统计数据
    system_details = {
        'database': db.session.query(func.count(User.id)).scalar() or 0,
        'memory': f"{psutil.virtual_memory().percent}%",
        'disk': f"{psutil.disk_usage('/').percent}%",
        'last_check': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    }
    stats = {
        'user_count': User.query.count(),
        'post_count': Post.query.filter_by(is_published=True).count(),
        'active_today': ActivityLog.query.filter(
            ActivityLog.created_at >= datetime.utcnow() - timedelta(days=1)
        ).count(),
        'system_status': check_system_status()
    }

    # 最近7天访问数据
    visit_data = get_visit_stats(days=7)

    # 最近活动日志
    activities = ActivityLog.query.order_by(
        ActivityLog.created_at.desc()
    ).limit(5).all()

    return render_template('admin/dashboard.html',
                           user_count=stats['user_count'],
                           post_count=stats['post_count'],
                           active_today=stats['active_today'],
                           system_status=stats['system_status'],
                           visit_dates=visit_data['dates'],
                           visit_counts=visit_data['counts'],
                           system_details=system_details,
                           recent_activities=activities)


def get_visit_stats(days=7):
    """获取访问统计数据"""
    date_from = datetime.utcnow() - timedelta(days=days)
    results = db.session.query(
        func.date(Visit.timestamp).label('date'),
        func.count(Visit.id).label('count')
    ).filter(
        Visit.timestamp >= date_from
    ).group_by(
        func.date(Visit.timestamp)
    ).order_by(
        'date'
    ).all()

    # 填充缺失日期
    dates = []
    counts = []
    for i in range(days):
        day = date_from + timedelta(days=i)
        date_str = day.strftime('%Y-%m-%d')
        count = next((r.count for r in results if r.date == day.date()), 0)
        dates.append(date_str)
        counts.append(count)

    return {'dates': dates, 'counts': counts}


@admin_bp.route('/users')
@login_required
@admin_required
def user_list():
    page = request.args.get('page', 1, type=int)
    per_page = 10

    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('admin/users/list.html', users=users)


@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    form = AddUserForm()
    form.role.choices = [(r.id, r.name) for r in Role.query.all()]

    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            password=form.password.data  # 会自动触发password setter
        )
        db.session.add(user)
        db.session.commit()
        flash('用户添加成功', 'success')
        return redirect(url_for('admin.user_list'))

    return render_template('admin/users/add.html', form=form)


@admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)

    # 防止删除自己
    if user.id == current_user.id:
        flash('不能删除当前登录的用户', 'danger')
        return redirect(url_for('admin.user_list'))

    db.session.delete(user)
    db.session.commit()
    flash('用户删除成功', 'success')
    return redirect(url_for('admin.user_list'))


@admin_bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = EditUserForm(obj=user)

    # 获取所有角色选项
    form.role.choices = [(r.id, r.name) for r in Role.query.all()]

    # 设置当前用户的角色（如果是多选）
    if request.method == 'GET':
        # 获取用户当前的角色ID（假设用户只有一个角色）
        if user.roles:  # 检查用户是否有角色
            form.role.data = user.roles[0].id  # 假设第一个角色

    if form.validate_on_submit():
        user.username = form.username.data
        user.email = form.email.data

        # 更新密码（如果提供了新密码）
        if form.password.data:
            user.password = form.password.data

        # 处理多对多角色关系
        selected_role = Role.query.get(form.role.data)
        if selected_role:
            # 清除现有角色并添加新角色
            user.roles = [selected_role]

        db.session.commit()
        flash('用户信息更新成功', 'success')
        return redirect(url_for('admin.user_list'))

    return render_template('admin/users/edit.html', form=form, user=user)


@admin_bp.route('/roles')
@login_required
@admin_required
def roles():
    roles = Role.query.options(db.joinedload(Role.users)).all()
    return render_template('admin/roles/list.html', roles=roles)


@admin_bp.route('/roles/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_role():
    """Add new role"""

    form = RoleForm()  # 创建表单实例

    if request.method == 'POST':
        if form.validate_on_submit():
            # 获取选中的权限
            selected_permission_names = [value for value in request.form.getlist('permissions')]
            # 这里需要根据你的模型结构处理权限
            # 处理表单提交
            role = Role(
                name=form.name.data,
                default=form.default.data,
                is_protected=form.is_protected.data,
                permissions=0
            )
            #添加选中的权限
            # 添加选中的权限
            new_permissions = 0
            for perm_name in selected_permission_names:
                # 验证权限值是否存在且激活
                permission = Permission.get_by_name(perm_name)
                if permission and permission.is_active:
                    new_permissions |= permission.value

            role.permissions_bitmask = new_permissions
            role.permissions = Permission.get_all_by_names(selected_permission_names)
            db.session.add(role)
            db.session.commit()
            flash('角色添加成功', 'success')
            return redirect(url_for('admin.roles'))

    available_permissions = Permission.get_all_active()
    permission_groups = Permission.get_permission_groups()
    return render_template('admin/roles/add_role.html', form=form, permission_groups=permission_groups,
                         available_permissions=available_permissions)


@admin_bp.route('/roles/<int:role_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_role(role_id):
    """编辑现有角色"""
    role = Role.query.get_or_404(role_id)

    # 检查权限
    if role.is_protected and not current_user.is_administrator():
        abort(403, "您不能编辑受保护的角色")

    # 创建表单实例并传入角色数据
    form = RoleForm(obj=role)

    if request.method == 'GET':
        # 设置当前权限选中状态
        current_permissions = role.get_permissions() if hasattr(role, 'get_permissions') else []

    if request.method == 'POST':
        if form.validate_on_submit():
            # 获取选中的权限值列表
            selected_permission_names = [value for value in request.form.getlist('permissions')]

            try:
                # 更新角色信息
                role.name = form.name.data
                role.default = form.default.data
                role.is_protected = form.is_protected.data

                # 更新权限（根据你的权限存储方式）
                # 更新权限 - 使用位掩码方式
                new_permissions = 0
                for perm_name in selected_permission_names:
                    # 验证权限值是否存在
                    permission = Permission.get_by_name(perm_name)
                    if permission and permission.is_active:
                        new_permissions |= permission.value

                role.permissions_bitmask = new_permissions
                role.permissions = Permission.get_all_by_names(selected_permission_names)
                role.updated_at = datetime.utcnow()

                db.session.commit()
                flash(f'角色 "{role.name}" 已更新成功', 'success')
                return redirect(url_for('admin.roles'))
            except Exception as e:
                db.session.rollback()
                flash(f'更新失败: {str(e)}', 'danger')

    available_permissions = Permission.get_all_active()
    permission_groups = Permission.get_permission_groups()

    return render_template('admin/roles/edit_role.html',
                           form=form,
                           role=role,
                           permission_groups=permission_groups,
                           all_permissions=available_permissions)


@admin_bp.route('/roles/<int:role_id>/delete_role', methods=['POST', 'GET'])
@login_required
@admin_required
def delete_role(role_id):
    """Delete a role"""
    role = Role.query.get_or_404(role_id)

    if role.is_protected:
        flash('Cannot delete protected roles', 'danger')
        return redirect(url_for('admin.roles'))

    try:
        Role.delete(role_id)
        flash(f'Role "{role.name}" has been deleted.', 'success')
    except ValueError as e:
        flash(str(e), 'danger')

    return redirect(url_for('admin.roles'))


@admin_bp.route('/posts', methods=['GET'])
@login_required
def posts():
    page = request.args.get('page', 1, type=int)
    per_page = 10  # Number of posts per page

    # Get all posts (or filter as needed)
    all_posts = Post.query.order_by(Post.created_at.desc()).all()

    # Calculate pagination values
    total_posts = len(all_posts)
    from math import ceil
    total_pages = ceil(total_posts / per_page)

    # Get posts for current page
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    posts = all_posts[start_idx:end_idx]
    return render_template('admin/posts/list.html',
                           posts=posts,
                           page=page,
                           per_page=per_page,
                           total_posts=total_posts,
                           total_pages=total_pages)


def create_post(title, content, author):
    """
    创建新帖子并保存到数据库
    :param title: 帖子标题
    :param content: 帖子内容
    :param author: 作者（User 对象）
    :return: 创建的 Post 对象
    :raises: 如果用户无权限，抛出 Forbidden
    """
    # 检查用户是否有写权限（假设有权限系统）
    if not author.can_write:  # 示例：假设 User 模型有 can_write 属性
        raise Forbidden("您没有发布帖子的权限")

    # 创建新帖子
    new_post = Post(
        title=title,
        content=content,
        author_id=author.id  # 或直接赋值 author=author（如果关系配置正确）
    )

    # 保存到数据库
    db.session.add(new_post)
    db.session.commit()

    current_app.logger.info(f"用户 {author.username} 创建了帖子《{title}》")
    return new_post


@admin_bp.route('/create_post', methods=['POST'])
@login_required
def handle_create_post():
    data = request.get_json()
    title = data.get('title')
    content = data.get('content')

    if not title or not content:
        return jsonify({"error": "标题和内容不能为空"}), 400

    try:
        post = create_post(title, content, current_user)
        return jsonify({
            "id": post.id,
            "title": post.title,
            "created_at": post.created_at.isoformat()
        }), 201
    except Forbidden as e:
        return jsonify({"error": str(e)}), 403


@admin_bp.route('/categories')
def categories():
    cates = Category.query.all()
    return render_template('admin/categories/list.html', categories=cates)


@admin_bp.route('/tags')
@login_required
def tags():
    tgs = Tag.query.all()
    return render_template('admin/tags/list.html', tags=tgs)


@admin_bp.route('/settings/site', methods=['GET', 'POST'])
@login_required
# @admin_required
def site_settings():
    settings = SiteSettings.get_settings()
    form = SiteSettingsForm(obj=settings)

    if form.validate_on_submit():
        form.populate_obj(settings)
        db.session.add(settings)
        db.session.commit()
        flash('站点设置已更新', 'success')
        return redirect(url_for('admin.site_settings'))

    return render_template('admin/settings/site.html', form=form)


@admin_bp.route('/backup/download/<filename>')
@login_required
@admin_required
def download_backup(filename):
    backup_dir = os.path.join(current_app.instance_path, 'backups')
    file_path = os.path.join(backup_dir, filename)

    if os.path.exists(file_path) and os.path.isfile(file_path):
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename
        )
    else:
        flash('文件不存在', 'danger')
        return redirect(url_for('admin.backup'))


@admin_bp.route('/backup/delete', methods=['POST'])
@login_required
@admin_required
def delete_backup():
    filename = request.form.get('filename')
    if not filename:
        flash('文件名不能为空', 'danger')
        return redirect(url_for('admin.backup'))

    backup_dir = os.path.join(current_app.instance_path, 'backups')
    file_path = os.path.join(backup_dir, filename)

    if os.path.exists(file_path) and os.path.isfile(file_path):
        try:
            os.remove(file_path)
            flash('备份文件已删除', 'success')
        except Exception as e:
            current_app.logger.error(f'删除备份文件失败: {str(e)}')
            flash('删除失败', 'danger')
    else:
        flash('文件不存在', 'danger')

    return redirect(url_for('admin.backup'))


@admin_bp.route('/backup', methods=['GET', 'POST'])
@login_required
@admin_required
def backup():
    backup_dir = os.path.join(current_app.instance_path, 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    # 获取页码参数，默认为第一页
    page = request.args.get('page', 1, type=int)
    per_page = 6  # 每页显示10个备份文件

    # 获取备份文件列表
    backups = []
    if os.path.exists(backup_dir):
        for filename in os.listdir(backup_dir):
            file_path = os.path.join(backup_dir, filename)
            if os.path.isfile(file_path) and (filename.endswith('.sql') or filename.endswith('.db')):
                file_info = {
                    'filename': filename,
                    'size': os.path.getsize(file_path),
                    'created_time': datetime.fromtimestamp(os.path.getctime(file_path))
                }
                backups.append(file_info)

    # 按创建时间倒序排序
    backups.sort(key=lambda x: x['created_time'], reverse=True)

    # 分页处理
    total_backups = len(backups)
    total_pages = (total_backups + per_page - 1) // per_page  # 使用整数除法计算总页数

    # 确保页码在有效范围内
    page = max(1, min(page, total_pages or 1))

    # 计算分页的起始和结束索引
    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, total_backups)

    # 获取当前页的备份文件
    paginated_backups = backups[start_idx:end_idx]

    # 计算当前页的显示范围
    start_item = start_idx + 1
    end_item = end_idx

    if request.method == 'POST':
        backup_type = request.form.get('backup_type', 'full')
        backup_file = create_backup(backup_type)

        if backup_file:
            flash('备份创建成功', 'success')
            return redirect(url_for('admin.backup'))
        else:
            flash('备份失败', 'danger')

    return render_template('admin/backup.html',
                           backups=paginated_backups,
                           page=page,
                           per_page=per_page,
                           total_backups=total_backups,
                           total_pages=total_pages,
                           start_item=start_item,
                           end_item=end_item)


@admin_bp.route('/generate_report')
@login_required
# @admin_required
def generate_report():
    # 生成PDF报表
    from weasyprint import HTML
    html = render_template('admin/report_template.html',
                           stats=get_dashboard_stats())
    pdf = HTML(string=html).write_pdf()

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'attachment; filename=report.pdf'
    return response


@admin_bp.route('/healthcheck')
@login_required
# @admin_required
def healthcheck():
    return jsonify({
        'status': check_system_status(),
        'timestamp': datetime.utcnow().isoformat(),
        'version': current_app.config['VERSION']
    })


active_users = {}


@admin_bp.route('/get_online_users')
@login_required
# @admin_required
def get_online_users():
    global active_users
    # Update current user's last activity
    if current_user.is_authenticated:
        active_users[current_user.id] = datetime.utcnow()

    # Clean up inactive users (5 minute timeout)
    timeout = datetime.utcnow() - timedelta(minutes=5)
    active_users = {k: v for k, v in active_users.items() if v > timeout}

    return jsonify({
        'count': len(active_users),
        'users': list(active_users.keys())
    })
