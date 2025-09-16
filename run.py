#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os, click
from time import time
from datetime import datetime
from flask import g, session, render_template
from flask import flash, make_response
from flask_admin.actions import action
from flask_admin.model.widgets import XEditableWidget
from flask_login import current_user
from flask_migrate import Migrate
from flask_admin.contrib.sqla import ModelView
from wtforms import BooleanField, ValidationError, PasswordField, TextAreaField
from werkzeug.security import generate_password_hash
from flask_debugtoolbar import DebugToolbarExtension
from getpass import getpass
import psutil
from datetime import datetime, timedelta
from sqlalchemy import func
#
from src import create_app, db, admin
from src.models import User, Role, Permission, ActivityLog, Post, Menu
from src.services.logger import log_activity
from src.utils.system import check_system_status

# from .src import create_app, db, admin
# from .src.models import User, Role, Permission, ActivityLog, Post, Menu
# from .src.services.logger import log_activity
# from .src.utils.system import check_system_status
# 创建应用实例
app = create_app(os.getenv('FLASK_CONFIG') or 'default')
app.config['FLASK_ENV'] = os.getenv('FLASK_ENV', 'production')  # 回退默认值
app.debug = (app.config['FLASK_ENV'] == 'development') or (app.config['FLASK_ENV'] == 'testing')

if(app.debug):
    toolbar = DebugToolbarExtension()
    toolbar.init_app(app)


@app.errorhandler(404)
def page_not_found(e):
    # 检查用户是否已登录
    is_logged_in = 'user_id' in session  # 根据您的登录实现调整

    return render_template('404.html',
                           is_logged_in=is_logged_in), 404

@app.template_filter('datetimeformat')
def datetimeformat(value, format='%Y-%m-%d %H:%M:%S'):
    """自定义日期时间格式化过滤器"""
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, '%Y-%m-%dT%H:%M:%S')
        except ValueError:
            return value
    return value.strftime(format)


@app.before_request
def before_request():
    g.start_time = time()


@app.context_processor
def inject_request_time():
    def request_time():
        if 'start_time' not in g:
            return 0.0
        return round(time() - g.start_time, 3)

    return dict(request_time=request_time())


@app.context_processor
def inject_system_stats():
    """注入系统统计信息到所有模板"""
    try:
        # 获取用户数量
        user_count = User.query.count()

        # 获取文章数量（如果有Post模型）
        post_count = 0
        if hasattr(app, 'extensions') and 'sqlalchemy' in app.extensions:
            try:
                post_count = Post.query.filter_by(is_published=True).count()
            except:
                post_count = 0

        # 获取今日活跃用户
        active_today = 0
        try:
            active_today = ActivityLog.query.filter(
                ActivityLog.created_at >= datetime.utcnow() - timedelta(days=1)
            ).count()
        except:
            active_today = 0

        # 系统信息
        system_details = {
            'database': user_count,
            'memory': f"{psutil.virtual_memory().percent}%",
            'disk': f"{psutil.disk_usage('/').percent}%",
            'last_check': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        }

        stats = {
            'user_count': user_count,
            'post_count': post_count,
            'active_today': active_today,
            'system_status': check_system_status()  # 你可以实现check_system_status函数
        }

        return {
            'system_details': system_details,
            'stats': stats,
            'system_status': stats['system_status'],
            'user_count': user_count
        }
    except Exception as e:
        # 如果出现错误，返回默认值
        app.logger.error(f"Error in context processor: {e}")
        return {
            'system_details': {
                'database': 0,
                'memory': '0%',
                'disk': '0%',
                'last_check': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
            },
            'stats': {
                'user_count': 0,
                'post_count': 0,
                'active_today': 0,
                'system_status': 'error'
            }
        }


class RoleModelView(ModelView):
    can_delete = False
    column_list = ['name', 'permissions']
    form_columns = ['name', 'permissions']


# 添加管理视图
class UserModelView(ModelView):
    column_list = ['username', 'email', 'confirmed', 'role_names', ]
    column_exclude_list = ['password_hash', 'password']
    form_excluded_columns = ['password', 'password_hash']
    form_columns = ['username', 'email', 'active', 'roles', 'password']
    form_extra_fields = {
        'password': PasswordField('新密码')
    }
    # 角色AJAX加载
    form_ajax_refs = {
        'roles': {
            'fields': ['name'],
            'page_size': 10
        }
    }
    column_searchable_list = ['username', 'email']
    column_filters = ['confirmed']
    action_disallowed_list = ['delete']
    can_export = True
    export_types = ['csv', 'excel']
    column_export_list = ['id', 'email', 'confirmed']
    can_edit = True
    can_create = False  # 禁止通过后台创建用户
    can_delete = False
    column_default_sort = [('confirmed', False), ('created_at', True)]
    # 设置confirmed字段的显示名称
    column_labels = {
        'confirmed': '邮箱已验证',
        'role_names': '角色',
        'active': '激活状态'
    }
    # 自动设置默认值
    form_args = {
        'confirmed': {
            'default': False
        }
    }

    # 权限控制（可选）
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_administrator()

    def validate_username(self, field):
        if field.data != current_user.username and User.query.filter_by(username=field.data).first():
            raise ValidationError('该用户名已被使用')

    def validate_email(self, field):
        if field.data != current_user.email and User.query.filter_by(email=field.data).first():
            raise ValidationError('该邮箱已被注册')

    def validate_new_password(self, field):
        if field.data:
            if not self.current_password.data:
                raise ValidationError('需要提供当前密码才能修改密码')
            if len(field.data) < 8:
                raise ValidationError('密码至少8个字符')
            if field.data != self.confirm_password.data:
                raise ValidationError('两次输入的密码不一致')

    page_size = 20

    form_overrides = {
        'confirmed': BooleanField
    }
    form_widget_args = {
        'confirmed': {
            'widget': XEditableWidget(),
            'data-type': 'select',
            'data-source': {'1': '是', '0': '否'}
        }
    }

    @action('confirm', '标记为已验证', '确定要将选中用户标记为已验证吗?')
    def action_confirm(self, ids):
        try:
            query = User.query.filter(User.id.in_(ids))
            query.update({'confirmed': True}, synchronize_session=False)
            db.session.commit()
            flash(f"{len(ids)} 个用户已标记为已验证")
        except Exception as ex:
            flash(str(ex), 'error')

    def on_model_change(self, form, model, is_created):
        if 'confirmed' in form.data:
            status = "已验证" if model.confirmed else "未验证"
            log_activity(f"用户 {model.email} 验证状态变更为: {status}")
        action = '创建' if is_created else '更新'
        log_activity(
            activity_type=f'user_{action}',
            details=f"{action}用户 {model.email}"
        )

    def on_model_delete(self, model):
        log_activity(
            activity_type='user_delete',
            details=f"删除用户 {model.email}"
        )


class ActivityLogView(ModelView):
    can_create = False
    can_edit = False
    column_list = ['created_at', 'user', 'activity_type', 'ip_address']
    column_filters = ['activity_type', 'created_at']
    column_searchable_list = ['details']
    page_size = 50

    def scaffold_list_columns(self):
        columns = super().scaffold_list_columns()
        columns['user'] = lambda v, c, m, n: m.user.email if m.user else '系统'
        return columns

    @action('export', '导出日志', '导出选中日志到CSV?')
    def export(self, ids):
        from io import StringIO
        import csv

        logs = ActivityLog.query.filter(ActivityLog.id.in_(ids)).all()
        si = StringIO()
        cw = csv.writer(si)

        cw.writerow(['时间', '用户', '操作类型', '详情'])
        for log in logs:
            cw.writerow([
                log.created_at,
                log.user.email if log.user else '系统',
                log.activity_type,
                log.details[:100]  # 限制长度
            ])

        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = "attachment; filename=logs.csv"
        return output


class PostModelView(ModelView):
    # 列表显示配置
    column_list = ['title', 'author', 'category', 'is_published', 'created_at']
    column_searchable_list = ['title', 'content']
    column_filters = ['is_published', 'category.name']

    # 表单配置
    form_columns = ['title', 'slug', 'content', 'category', 'tags', 'is_published']
    form_ajax_refs = {
        'author': {
            'fields': ['username', 'email'],
            'page_size': 10
        },
        'tags': {
            'fields': ['name'],
            'page_size': 10
        }
    }

    # 使用WYSIWYG编辑器
    form_overrides = dict(content=TextAreaField)
    form_widget_args = {
        'content': {
            'class': 'ckeditor',
            'rows': 20
        }
    }

    def on_model_change(self, form, model, is_created):
        if is_created and not model.author:
            model.author = current_user


# 注册视图
admin.add_view(PostModelView(Post, db.session, name='文章管理', category='内容'))
admin.add_view(UserModelView(User, db.session, name='用户管理', category='用户'))
admin.add_view(ModelView(Role, db.session))
admin.add_view(ActivityLogView(ActivityLog, db.session, name='操作日志'))


@app.shell_context_processor
def make_shell_context():
    return dict(db=db, User=User, Role=Role, Permission=Permission)


# 在create-superuser命令开始时强制刷新
from sqlalchemy import inspect


def check_table_structure():
    insp = inspect(db.engine)
    if 'is_protected' not in [col['name'] for col in insp.get_columns('roles')]:
        raise RuntimeError("数据库结构不匹配，请运行迁移")


if __name__ == '__main__':
    # 生产环境推荐使用Gunicorn或uWSGI运行
    if os.getenv('FLASK_ENV') == 'production':
        from gevent import pywsgi

        server = pywsgi.WSGIServer(('0.0.0.0', 5000), app)
        server.serve_forever()
    else:
        # 开发环境
        app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
