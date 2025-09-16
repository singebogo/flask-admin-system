# admin/views/menus.py
from flask import render_template, request, jsonify, flash, redirect, url_for, Blueprint
from flask_login import login_required, current_user
from ..models import Menu, Permission, db
from ..decorators import admin_required
from ..forms.menusForms import MenuForm


menus_bp = Blueprint('menus', __name__, url_prefix='/menus')

@menus_bp.route('/index')
@admin_required
def menu_management():
    """菜单管理页面"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 5, type=int)

    # 获取顶级菜单并分页
    pagination = Menu.query.filter_by(parent_id=None).paginate(
        page=page, per_page=per_page, error_out=False
    )

    # 获取所有菜单（包括子菜单）用于显示
    menus = []
    for menu in pagination.items:
        menus.append(menu)
        menus.extend(menu.children)

    return render_template('admin/menus/index.html',
                           menus=menus,
                           pagination=pagination)


@menus_bp.route('/data')
@admin_required
def get_menus_data():
    """获取菜单数据（JSON格式）"""
    menus = Menu.get_menu_tree()
    return jsonify(menus)


@menus_bp.route('/add', methods=['GET', 'POST'])
@admin_required
def add_menu():
    """添加菜单"""
    form = MenuForm()

    # 动态设置父菜单选项（每次请求都重新加载）
    form.parent_id.choices = [(0, '无父菜单')] + [
        (m.id, m.name) for m in Menu.query.filter_by(parent_id=None).order_by(Menu.order).all()
    ]

    # 动态设置权限选项
    form.required_permission.choices = [(0, '无权限要求')]
    for name in dir(Permission):
        if (name.isupper() and
                not name.startswith('_') and
                isinstance(getattr(Permission, name), int)):
            desc = Permission.DESCRIPTIONS.get(name, '')
            form.required_permission.choices.append(
                (getattr(Permission, name), f"{name} - {desc}")
            )

    if form.validate_on_submit():
        try:
            menu = Menu(
                name=form.name.data,
                icon=form.icon.data,
                url=form.url.data,
                order=form.order.data,
                parent_id=form.parent_id.data if form.parent_id.data != 0 else None,
                required_permission=form.required_permission.data,
                is_active=form.is_active.data,
                is_system=form.is_system.data
            )

            db.session.add(menu)
            db.session.commit()

            flash('菜单添加成功', 'success')
            return redirect(url_for('menus.menu_management'))

        except Exception as e:
            db.session.rollback()
            flash(f'添加失败: {str(e)}', 'error')

    # 获取所有权限选项（用于模板显示）
    permissions = []
    for name in dir(Permission):
        if (name.isupper() and
                not name.startswith('_') and
                isinstance(getattr(Permission, name), int)):
            permissions.append({
                'name': name,
                'value': getattr(Permission, name),
                'description': Permission.DESCRIPTIONS.get(name, '')
            })

    # 获取父菜单选项（用于模板显示）
    parent_menus = Menu.query.filter_by(parent_id=None).order_by(Menu.order).all()

    return render_template('admin/menus/add.html',
                           form=form,
                           permissions=permissions,
                           parent_menus=parent_menus)


@menus_bp.route('/edit/<int:menu_id>', methods=['GET', 'POST'])
@admin_required
def edit_menu(menu_id):
    """编辑菜单"""
    menu = Menu.query.get_or_404(menu_id)

    if request.method == 'POST':
        try:
            menu.name = request.form.get('name')
            menu.icon = request.form.get('icon')
            menu.url = request.form.get('url')
            menu.order = int(request.form.get('order', 0))
            menu.parent_id = request.form.get('parent_id') or None
            menu.required_permission = int(request.form.get('required_permission', 0))
            menu.is_active = bool(request.form.get('is_active'))

            db.session.commit()
            flash('菜单更新成功', 'success')
            return redirect(url_for('menus.menu_management'))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'error')

    permissions = []
    for name in dir(Permission):
        if (name.isupper() and
                not name.startswith('_') and
                isinstance(getattr(Permission, name), int)):
            permissions.append({
                'name': name,
                'value': getattr(Permission, name),
                'description': Permission.DESCRIPTIONS.get(name, '')
            })

    parent_menus = Menu.query.filter_by(parent_id=None).all()

    return render_template('admin/menus/edit.html',
                           menu=menu,
                           permissions=permissions,
                           parent_menus=parent_menus)


@menus_bp.route('/delete/<int:menu_id>')
@admin_required
def delete_menu(menu_id):
    """删除菜单"""
    menu = Menu.query.get_or_404(menu_id)

    if menu.is_system:
        flash('系统菜单不能删除', 'error')
        return redirect(url_for('menus.menu_management'))

    try:
        # 先删除子菜单
        for child in menu.children:
            db.session.delete(child)

        db.session.delete(menu)
        db.session.commit()
        flash('菜单删除成功', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败: {str(e)}', 'error')

    return redirect(url_for('menus.menu_management'))