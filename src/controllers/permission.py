# admin/views/permissions.py
from flask import render_template, request, jsonify, flash, redirect, url_for, Blueprint
from flask_login import login_required, current_user
from ..decorators import admin_required
from ..models import Permission, Role, db, Menu

permission_bp = Blueprint('permission', __name__, url_prefix='/permission')


@permission_bp.route('/index')
@admin_required
@login_required
def permission_management():
    """权限管理页面"""
    # 获取所有权限组（基于category字段）
    permission_groups = Permission.get_permission_groups()

    # 获取所有权限详情
    all_permissions = Permission.get_all_active()

    # 转换为前端需要的格式
    permissions_data = []
    for perm in all_permissions:
        permissions_data.append({
            'id': perm.id,
            'name': perm.name,
            'code': perm.code,
            'value': perm.value,
            'description': perm.description,
            'category': perm.category,
            'is_active': perm.is_active
        })

    # 按权限组分组
    grouped_permissions = {}
    for perm in permissions_data:
        category = perm['category'] or 'other'
        if category not in grouped_permissions:
            grouped_permissions[category] = []
        grouped_permissions[category].append(perm)

    return render_template('admin/permissions/index.html',
                           permission_groups=grouped_permissions,
                           all_permissions=permissions_data)


@permission_bp.route('/api/<int:permission_id>')
@admin_required
@login_required
def get_permission_data(permission_id):
    """获取单个权限数据（API接口）"""
    try:
        perm = Permission.query.get_or_404(permission_id)

        return jsonify({
            'id': perm.id,
            'name': perm.name,
            'code': perm.code,
            'value': perm.value,
            'description': perm.description,
            'category': perm.category,
            'is_active': perm.is_active
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/role/<int:role_id>')
@admin_required
@login_required
def role_permissions(role_id):
    """查看角色的权限配置"""
    role = Role.query.get_or_404(role_id)

    # 获取所有权限
    all_permissions = []
    for name in Permission.get_constant_names():
        has_perm = role.has_permission(name)
        perm = Permission.get_by_name(name)
        all_permissions.append({
            'name': name,
            'value': perm.value if perm else 0,
            'description': Permission.get_description(name),
            'has_permission': has_perm,
            'group': Permission.get_permission_group(name)
        })

    return render_template('admin/permissions/role_permissions.html',
                           role=role,
                           permissions=all_permissions,
                           permission_groups=Permission.get_permission_groups())

@permission_bp.route('/role/<int:role_id>/update', methods=['POST'])
@admin_required
@login_required
def update_role_permissions(role_id):
    """更新角色权限"""
    role = Role.query.get_or_404(role_id)

    try:
        # 获取选中的权限值
        selected_permissions = request.form.getlist('permissions')
        permission_values = [int(value) for value in selected_permissions]

        # 计算新的权限位
        new_permissions = 0
        for perm_value in permission_values:
            new_permissions |= perm_value

        # 更新角色权限
        role.permissions = new_permissions
        db.session.commit()

        flash(f'角色 "{role.name}" 的权限已更新', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'权限更新失败: {str(e)}', 'error')

    return redirect(url_for('permission.role_permissions', role_id=role_id))


@permission_bp.route('/delete/<int:permission_id>', methods=['POST'])
@admin_required
@login_required
def delete_permission(permission_id):
    """删除权限"""
    try:
        perm = Permission.query.get_or_404(permission_id)

        # 检查是否有角色使用此权限
        from ..models import role_permissions
        role_count = db.session.query(role_permissions).filter(
            role_permissions.c.permission_id == permission_id
        ).count()

        if role_count > 0:
            return jsonify({
                'error': '无法删除权限',
                'message': f'有 {role_count} 个角色正在使用此权限'
            }), 400

        # 检查是否有菜单绑定此权限
        menu_count = Menu.query.filter(
            (Menu.permission_required == perm.code) |
            (Menu.permission_required.like(f'%{perm.code}%'))
        ).count()

        if menu_count > 0:
            return jsonify({
                'error': '无法删除权限',
                'message': f'有 {menu_count} 个菜单正在使用此权限'
            }), 400

        # 软删除（设置为非激活状态）
        perm.is_active = False
        db.session.commit()

        return jsonify({'message': '权限已禁用成功'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/update/<int:permission_id>', methods=['POST'])
@admin_required
@login_required
def update_permission(permission_id):
    """更新权限"""
    try:
        data = request.get_json()
        name = data.get('name')
        code = data.get('code')
        value = data.get('value')
        description = data.get('description')
        category = data.get('category')
        is_active = data.get('is_active', True)

        # 验证数据
        if not all([name, code, value, description]):
            return jsonify({'error': '缺少必要参数'}), 400

        # 获取权限
        perm = Permission.query.get_or_404(permission_id)

        # 检查新名称是否已被其他权限使用
        if name != perm.name and Permission.query.filter_by(name=name).first():
            return jsonify({'error': '权限名称已存在'}), 400

        # 检查新代码是否已被其他权限使用
        if code != perm.code and Permission.query.filter_by(code=code).first():
            return jsonify({'error': '权限代码已存在'}), 400

        # 检查新权限值是否已被其他权限使用
        if value != perm.value and Permission.query.filter_by(value=value).first():
            return jsonify({'error': '权限值已存在'}), 400

        # 更新权限
        perm.name = name
        perm.code = code
        perm.value = value
        perm.description = description
        perm.category = category
        perm.is_active = is_active

        db.session.commit()

        return jsonify({
            'message': '权限更新成功',
            'permission': perm.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/create', methods=['POST'])
@admin_required
@login_required
def create_permission():
    """创建新权限"""
    try:
        data = request.get_json()
        name = data.get('name')
        code = data.get('code')
        value = data.get('value')
        description = data.get('description')
        category = data.get('category')

        # 验证数据
        if not all([name, code, value, description]):
            return jsonify({'error': '缺少必要参数'}), 400

        # 检查权限名称是否已存在
        if Permission.query.filter_by(name=name).first():
            return jsonify({'error': '权限名称已存在'}), 400

        # 检查权限代码是否已存在
        if Permission.query.filter_by(code=code).first():
            return jsonify({'error': '权限代码已存在'}), 400

        # 检查权限值是否已存在
        if Permission.query.filter_by(value=value).first():
            return jsonify({'error': '权限值已存在'}), 400

        # 创建新权限
        new_permission = Permission(
            name=name,
            code=code,
            value=value,
            description=description,
            category=category,
            is_active=True
        )

        db.session.add(new_permission)
        db.session.commit()

        return jsonify({
            'message': '权限创建成功',
            'permission': new_permission.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/categories')
@admin_required
@login_required
def get_categories():
    """获取所有权限分类"""
    try:
        # 获取所有不重复的分类
        categories = db.session.query(Permission.category).distinct().filter(
            Permission.category.isnot(None),
            Permission.is_active == True
        ).all()

        category_list = [cat[0] for cat in categories if cat[0]]

        return jsonify({'categories': category_list})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/check-unique')
@admin_required
@login_required
def check_unique():
    """检查字段是否唯一"""
    try:
        field = request.args.get('field')
        value = request.args.get('value')
        exclude_id = request.args.get('exclude_id', type=int)

        if not field or not value:
            return jsonify({'error': '缺少参数'}), 400

        query = Permission.query.filter(getattr(Permission, field) == value)

        if exclude_id:
            query = query.filter(Permission.id != exclude_id)

        exists = query.first() is not None

        return jsonify({'exists': exists, 'unique': not exists})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/max-value')
@admin_required
@login_required
def get_max_permission_value():
    """获取当前最大权限值"""
    try:
        # 获取当前最大的权限值
        max_value = db.session.query(db.func.max(Permission.value)).filter(
            Permission.is_active == True
        ).scalar()

        # 如果没有权限，默认从1开始
        max_value = max_value or 0

        return jsonify({'max_value': max_value})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@permission_bp.route('/categories', methods=['POST'])
@admin_required
@login_required
def create_category():
    """创建新分类"""
    try:
        data = request.get_json()
        category_name = data.get('name')

        if not category_name:
            return jsonify({'error': '分类名称不能为空'}), 400

        # 检查分类是否已存在
        existing_category = db.session.query(Permission.category).filter(
            Permission.category == category_name
        ).first()

        if existing_category:
            return jsonify({'error': '分类已存在'}), 400

        # 这里可以添加分类到数据库的逻辑
        # 例如创建一个专门的分类表，或者只是返回成功
        # 由于分类信息存储在权限的category字段中，不需要单独的表

        return jsonify({'message': '分类创建成功', 'category': category_name}), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 500