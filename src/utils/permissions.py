import json
from datetime import datetime
from flask import current_app
from ..models import Permission


def get_permission_tree():
    """获取完整的权限树结构（按分类分组）"""
    permission_tree = {}

    # 从数据库获取所有激活的权限
    permissions = Permission.query.filter_by(is_active=True).order_by(Permission.category, Permission.value).all()

    for permission in permissions:
        category = permission.category or 'other'
        if category not in permission_tree:
            permission_tree[category] = []

        permission_tree[category].append({
            'name': permission.name,
            'code': permission.code,
            'value': permission.value,
            'description': permission.description,
            'binary': f"{permission.value:012b}",  # 12位二进制显示
            'is_active': permission.is_active
        })

    return permission_tree


def export_permissions_config(format='json'):
    """导出权限配置

    Args:
        format: 导出格式，支持 'json', 'python', 'yaml'

    Returns:
        根据格式返回相应的配置数据
    """
    # 获取所有权限
    permissions = Permission.query.filter_by(is_active=True).order_by(Permission.value).all()

    # 构建配置数据
    config = {
        'metadata': {
            'exported_at': datetime.utcnow().isoformat(),
            'total_permissions': len(permissions),
            'version': '1.0'
        },
        'permissions': {},
        'categories': {}
    }

    # 组织权限数据
    for perm in permissions:
        config['permissions'][perm.name] = {
            'code': perm.code,
            'value': perm.value,
            'description': perm.description,
            'category': perm.category,
            'is_active': perm.is_active,
            'binary': f"{perm.value:012b}"
        }

        # 按分类组织
        category = perm.category or 'other'
        if category not in config['categories']:
            config['categories'][category] = []
        config['categories'][category].append(perm.name)

    # 根据格式返回
    if format == 'json':
        return json.dumps(config, ensure_ascii=False, indent=2)

    elif format == 'python':
        # 生成Python代码格式
        python_code = "# Auto-generated permissions configuration\n"
        python_code += f"# Exported at: {config['metadata']['exported_at']}\n\n"

        python_code += "PERMISSIONS = {\n"
        for name, data in config['permissions'].items():
            python_code += f"    '{name}': {data['value']},  # {data['description']}\n"
        python_code += "}\n\n"

        python_code += "PERMISSION_GROUPS = {\n"
        for category, perm_names in config['categories'].items():
            python_code += f"    '{category}': {perm_names},\n"
        python_code += "}\n\n"

        python_code += "PERMISSION_DESCRIPTIONS = {\n"
        for name, data in config['permissions'].items():
            python_code += f"    '{name}': '{data['description']}',\n"
        python_code += "}\n"

        return python_code

    elif format == 'yaml':
        try:
            import yaml
            return yaml.dump(config, allow_unicode=True, sort_keys=False)
        except ImportError:
            return "YAML format requires PyYAML package. Use JSON format instead."

    else:
        raise ValueError(f"Unsupported format: {format}")


def export_to_file(filename=None, format='json'):
    """导出权限配置到文件"""
    if not filename:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"permissions_export_{timestamp}.{format}"

    content = export_permissions_config(format)

    with open(filename, 'w', encoding='utf-8') as f:
        f.write(content)

    return filename


def generate_permission_constants():
    """生成权限常量Python文件"""
    permissions = Permission.query.filter_by(is_active=True).order_by(Permission.value).all()

    code = '''"""
Auto-generated permission constants
Generated from database permissions
"""

class Permission:
    """权限常量类"""\n\n'''

    # 添加权限常量
    for perm in permissions:
        code += f"    {perm.name} = {perm.value}  # {perm.description}\n"

    code += "\n    # 权限分组\n"

    # 按分类分组
    categories = {}
    for perm in permissions:
        category = perm.category or 'other'
        if category not in categories:
            categories[category] = []
        categories[category].append(perm.name)

    code += "    PERMISSION_GROUPS = {\n"
    for category, names in categories.items():
        code += f"        '{category}': {names},\n"
    code += "    }\n\n"

    code += "    # 权限描述\n"
    code += "    DESCRIPTIONS = {\n"
    for perm in permissions:
        code += f"        '{perm.name}': '{perm.description}',\n"
    code += "    }\n\n"

    code += "    @classmethod\n"
    code += "    def get_constant_names(cls):\n"
    code += "        \"\"\"获取所有权限常量名称\"\"\"\n"
    code += "        return [name for name in dir(cls) \n"
    code += "                if name.isupper() and not name.startswith('_')]\n"

    # 写入文件
    filename = "permission_constants.py"
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(code)

    return filename