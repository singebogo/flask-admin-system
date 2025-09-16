from ..models import Role, Permission, Menu
from ...src import db

import click
from flask import current_app


def init_system_menus():
    """初始化系统菜单"""
    # 确保在应用上下文中
    if not current_app:
        click.echo(click.style("❌ 需要在Flask应用上下文中运行", fg='red'))
        return

    system_menus = [
        {'name': '控制台', 'icon': 'fas fa-tachometer-alt', 'url': '/admin/index',
         'required_permission': 'VIEW_DASHBOARD', 'order': 1, 'is_system': True},

        {'name': '用户管理', 'icon': 'fas fa-users', 'url': '/admin/users',
         'required_permission': 'MANAGE_USERS', 'order': 2, 'is_system': True},

        {'name': '角色管理', 'icon': 'fas fa-user-shield', 'url': '/admin/roles',
         'required_permission': 'MANAGE_USERS', 'order': 3, 'is_system': True},

        {'name': '菜单管理', 'icon': 'fas fa-bars', 'url': '/menus/index',
         'required_permission': 'SYSTEM_SETTINGS', 'order': 4, 'is_system': True},

        {'name': '权限管理', 'icon': 'fas fa-key', 'url': '/permission/index',
         'required_permission': 'MANAGE_PERMISS', 'order': 5, 'is_system': True},

        {'name': '内容管理', 'icon': 'fas fa-file-alt', 'url': '/admin/posts',
         'required_permission': 'MANAGE_CONTENT', 'order': 6, 'is_system': True,
         'children': [
             {'name': '文章管理', 'url': '/admin/posts', 'order': 1,
              'required_permission': 'MANAGE_CONTENT', 'is_system': True},
             {'name': '分类管理', 'url': '/admin/categories', 'order': 2,
              'required_permission': 'MANAGE_CONTENT', 'is_system': True},
             {'name': '标签管理', 'url': '/admin/tags', 'order': 3,
              'required_permission': 'MANAGE_CONTENT', 'is_system': True}
         ]},

        {'name': '系统设置', 'icon': 'fas fa-cog', 'url': '/admin/settings/site',
         'required_permission': 'SYSTEM_SETTINGS', 'order': 7, 'is_system': True,
         'children': [
             {'name': '站点设置', 'url': '/admin/settings/site', 'order': 1,
              'required_permission': 'SYSTEM_SETTINGS', 'is_system': True},
             {'name': '邮件设置', 'url': '/admin/settings/email', 'order': 2,
              'required_permission': 'SYSTEM_SETTINGS', 'is_system': True},
             {'name': '数据备份', 'url': '/admin/backup', 'order': 3,
              'required_permission': 'DATA_BACKUP', 'is_system': True}
         ]}
    ]

    try:
        # 创建菜单
        create_menus(system_menus)
        click.echo(click.style("✅ 系统菜单创建完成！", fg='green'))

        # 绑定角色菜单权限
        bind_role_menus()
        click.echo(click.style("✅ 角色菜单权限绑定完成！", fg='green'))

    except Exception as e:
        db.session.rollback()
        click.echo(click.style(f"❌ 初始化失败: {str(e)}", fg='red'))
        raise


def create_menus(menu_data, parent=None):
    """递归创建菜单"""
    for data in menu_data:
        # 查找或创建菜单
        menu = Menu.query.filter_by(name=data['name']).first()
        if not menu:
            menu = Menu()

        # 设置菜单属性
        menu.name = data['name']
        menu.icon = data.get('icon', '')
        menu.url = data.get('url', '')
        menu.order = data.get('order', 0)
        menu.is_active = True
        menu.is_system = data.get('is_system', False)
        menu.parent = parent

        # 处理权限
        perm_name = data.get('required_permission')
        if perm_name:
            permission = Permission.query.filter_by(name=perm_name).first()
            if permission:
                menu.required_permission = permission.value
            else:
                click.echo(click.style(f"⚠️  权限 '{perm_name}' 不存在，菜单 '{data['name']}' 将不设权限限制", fg='yellow'))
                menu.required_permission = 0
        else:
            menu.required_permission = 0

        db.session.add(menu)
        db.session.flush()  # 获取ID用于子菜单

        # 处理子菜单
        if 'children' in data:
            create_menus(data['children'], menu)


def bind_role_menus():
    """绑定角色菜单权限"""
    # 获取角色
    admin_role = Role.query.filter_by(name='Administrator').first()
    moderator_role = Role.query.filter_by(name='Moderator').first()
    user_role = Role.query.filter_by(name='User').first()

    if not all([admin_role, moderator_role, user_role]):
        click.echo(click.style("❌ 角色不存在，请先初始化角色数据", fg='red'))
        return

    # 获取所有菜单
    all_menus = Menu.query.all()

    # 管理员拥有所有菜单
    admin_role.accessible_menus = all_menus

    # 版主菜单 - 查看仪表板和管理内容
    moderator_menus = []
    view_dashboard_perm = Permission.query.filter_by(name='VIEW_DASHBOARD').first()
    manage_content_perm = Permission.query.filter_by(name='MANAGE_CONTENT').first()

    if view_dashboard_perm and manage_content_perm:
        moderator_menus = Menu.query.filter(
            (Menu.required_permission == 0) |
            (Menu.required_permission == view_dashboard_perm.value) |
            (Menu.required_permission == manage_content_perm.value)
        ).all()
    moderator_role.accessible_menus = moderator_menus

    # 普通用户菜单 - 仅查看仪表板
    user_menus = []
    if view_dashboard_perm:
        user_menus = Menu.query.filter(
            (Menu.required_permission == 0) |
            (Menu.required_permission == view_dashboard_perm.value)
        ).all()
    user_role.accessible_menus = user_menus

    db.session.commit()