# app/cli.py  初始化角色数据
from datetime import datetime, timedelta
import click, json
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash


def register_commands(app, db):
    """初始化所有CLI命令"""
    from .models import User, Visit, Menu, Role, ActivityLog

    @app.cli.command("initdb")
    @click.option('--drop', is_flag=True, help='Create after drop.')
    def initdb(drop):
        """Initialize the database."""
        if drop:
            click.confirm('This operation will delete the database, do you want to continue?', abort=True)
            db.drop_all()
            click.echo('Drop tables.')
        db.create_all()
        Role.insert_roles()
        click.echo('Initialized database.')

    # 添加自动清理旧日志
    @app.cli.command('clean-logs')
    @click.argument('days', default=90)
    def clean_logs(days):
        """清理超过指定天数的日志"""
        from datetime import datetime, timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        ActivityLog.query.filter(ActivityLog.created_at < cutoff).delete()
        db.session.commit()

    @app.cli.command('clean-visits')
    @click.argument('days', default=90)
    def clean_visits(days):
        """清理指定天数前的访问记录"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        Visit.query.filter(Visit.timestamp < cutoff).delete()
        db.session.commit()

    @app.cli.command('create-superuser')
    @click.option('--username', default='admin', help='超级管理员用户名')
    @click.option('--email', default='oldkangMe@163.com', prompt=True, help='管理员邮箱')
    @click.option('--password', default='admin123', prompt=True, hide_input=True,
                  confirmation_prompt=True, help='管理员密码')
    def deploy(username, email, password):
        """初始化系统并创建超级管理员账户"""

        click.echo("正在初始化系统...")

        try:

            # 1. 确保管理员角色存在
            admin_role = Role.query.filter_by(name='Administrator').first()
            if admin_role and User.query.filter(User.roles.contains(admin_role)).first():
                click.echo(f'⚠{admin_role}超级管理员已存在，使用 flask create-superuser --force 强制创建')
                return
            if not admin_role:
                # 初始化角色权限
                # admin_role = Role.query.filter_by(name='Administrator').first()
                # admin_role = Role(
                #     name='admin',
                #     permissions=0xff,  # 所有权限
                #     is_protected=True  # 受保护角色，不可删除
                # )
                # db.session.add(admin_role)
                # db.session.flush()
                click.echo("-> 获取角色失败， 请执行命令 init-system 初始化项目 <-_->")
                return

            # 2. 创建或更新超级用户
            admin = User.query.filter_by(email=email).first()
            click.echo(click.style(f"✅ 查找超级用户{admin} {admin_role}！", fg='green'))
            if admin:
                if click.confirm(f"邮箱 {email} 已注册，是否更新为超级管理员？"):
                    admin.is_superuser = True
                    admin.roles = [admin_role]
                    admin.password_hash = generate_password_hash(password)
                    click.echo("-> 更新现有用户为超级管理员")
            else:
                click.echo(click.style(f"✅ 开始创建超级用户{username} {email}  {password}！", fg='green'))
                admin = User(
                    username=username,
                    email=email,
                    password=password,
                    is_admin=True,
                    is_protected=True,  # 受保护用户
                    roles=[admin_role],
                    confirmed=True  # 免邮箱验证
                )
                admin.is_admin = True
                click.echo(click.style(f"✅ 超级用户{admin}！", fg='green'))
                db.session.add(admin)
                click.echo(f"-> 创建超级管理员 {username}")
                click.echo(f'📧 邮箱: {email}')

            # 3. 确保默认角色存在
            default_role = Role.query.filter_by(default=True).first()

            if not default_role:
                default_role = Role(
                    name='user',
                    default=True,
                    permissions=0x01  # 基础权限
                )
                db.session.add(default_role)
                click.echo(f"-> 创建默认用户角色 {default_role}")

            db.session.commit()

        except Exception as e:
            db.session.rollback()
            click.echo(click.style(f"❌ 初始化失败: {str(e)}", fg='red'))
            if app.debug:
                import traceback
                traceback.print_exc()

    @app.cli.command('init-menus')
    @with_appcontext
    def init_menus_command():
        """初始化系统菜单"""
        from .utils.menu_init import init_system_menus
        init_system_menus()
        click.echo('✅ 系统菜单初始化完成')

    @app.cli.command('export-menus')
    @with_appcontext
    def export_menus_command():
        """导出菜单配置"""
        menus = Menu.get_menu_tree()
        with open('menus_export.json', 'w', encoding='utf-8') as f:
            json.dump(menus, f, ensure_ascii=False, indent=2)
        click.echo('✅ 菜单配置已导出到 menus_export.json')

    @app.cli.command('init-permission')
    @with_appcontext
    def init_menus_command():
        """初始化系统权限"""
        from .utils.permission_init import init_permissions
        init_permissions()
        click.echo('✅ 系统权限初始化完成')

    @app.cli.command('init-system')
    @with_appcontext
    def init_all_command():
        """初始化所有系统数据"""
        try:
            # 初始化权限
            from .utils.permission_init import init_permissions, init_roles, init_role_permissions
            init_permissions()
            click.echo(click.style('✅ 权限初始化完成', fg='green'))

            # 初始化角色
            init_roles()
            click.echo(click.style('✅ 角色初始化完成', fg='green'))

            # 初始化菜单
            from .utils.menu_init import init_system_menus
            init_system_menus()
            click.echo(click.style('✅ 菜单初始化完成', fg='green'))

            # 初始化角色权限关联
            init_role_permissions()
            click.echo(click.style('✅ 角色权限关联初始化完成', fg='green'))

        except Exception as e:
            click.echo(click.style(f'❌ 初始化失败: {str(e)}', fg='red'), err=True)

    @app.cli.command('export-permissions')
    @click.option('--format', default='json',
                  type=click.Choice(['json', 'python', 'yaml']),
                  help='导出格式')
    @click.option('--output', '-o', help='输出文件名')
    @with_appcontext
    def export_permissions_command(format, output):
        """导出权限配置"""
        try:
            from .utils.permissions import export_to_file, generate_permission_constants

            if format == 'python':
                filename = generate_permission_constants()
                click.echo(click.style(f'✅ 权限常量已导出到: {filename}', fg='green'))
            else:
                filename = export_to_file(output, format)
                click.echo(click.style(f'✅ 权限配置已导出到: {filename}', fg='green'))

        except Exception as e:
            click.echo(click.style(f'❌ 导出失败: {str(e)}', fg='red'), err=True)

    @app.cli.command('show-permissions')
    @click.option('--format', default='table',
                  type=click.Choice(['table', 'json', 'tree']),
                  help='显示格式')
    @with_appcontext
    def show_permissions_command(format):
        """显示权限信息"""
        try:
            from .utils.permissions import get_permission_tree

            if format == 'json':
                import json
                tree = get_permission_tree()
                click.echo(json.dumps(tree, ensure_ascii=False, indent=2))

            elif format == 'tree':
                tree = get_permission_tree()
                for category, permissions in tree.items():
                    click.echo(click.style(f"\n{category}:", fg='cyan'))
                    for perm in permissions:
                        click.echo(f"  {perm['name']} ({perm['value']}): {perm['description']}")

            else:  # table format
                from .models import Permission
                permissions = Permission.query.filter_by(is_active=True).order_by(Permission.value).all()

                click.echo(f"{'名称':<20} {'代码':<20} {'值':<6} {'分类':<15} {'描述'}")
                click.echo("-" * 80)

                for perm in permissions:
                    click.echo(f"{perm.name:<20} {perm.code:<20} {perm.value:<6} "
                               f"{perm.category or '无':<15} {perm.description}")

        except Exception as e:
            click.echo(click.style(f'❌ 显示失败: {str(e)}', fg='red'), err=True)
