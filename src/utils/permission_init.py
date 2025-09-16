import pyotp
from ..models import Permission, Role
from ...src import db


def init_permissions():
    """初始化系统权限数据"""
    permissions_data = [
        # 基础权限
        {'name': 'FOLLOW', 'code': 'user_follow', 'value': 1, 'category': 'basic',
         'description': '关注其他用户'},
        {'name': 'COMMENT', 'code': 'content_comment', 'value': 2, 'category': 'basic',
         'description': '发表评论'},
        {'name': 'WRITE', 'code': 'content_write', 'value': 4, 'category': 'basic',
         'description': '撰写文章'},
        {'name': 'MODERATE', 'code': 'content_moderate', 'value': 8, 'category': 'moderation',
         'description': '内容审核管理'},
        {'name': 'ADMIN', 'code': 'system_admin', 'value': 16, 'category': 'administration',
         'description': '系统管理员权限'},

        # 菜单访问权限
        {'name': 'VIEW_DASHBOARD', 'code': 'menu_dashboard', 'value': 32, 'category': 'menu_access',
         'description': '查看控制面板'},
        {'name': 'MANAGE_USERS', 'code': 'menu_users', 'value': 64, 'category': 'menu_access',
         'description': '管理用户账户'},
        {'name': 'MANAGE_CONTENT', 'code': 'menu_content', 'value': 128, 'category': 'menu_access',
         'description': '管理文章内容'},
        {'name': 'MANAGE_PERMISS', 'code': 'menu_permiss', 'value': 256, 'category': 'menu_access',
         'description': '管理权限'},
        {'name': 'MANAGE_ROLE', 'code': 'menu_roles', 'value': 512, 'category': 'menu_access',
         'description': '管理角色'},
        {'name': 'SYSTEM_SETTINGS', 'code': 'menu_settings', 'value': 1024, 'category': 'menu_access',
         'description': '系统设置管理'},
        {'name': 'DATA_BACKUP', 'code': 'menu_backup', 'value': 2048, 'category': 'menu_access',
         'description': '数据备份恢复'}
    ]

    for data in permissions_data:
        permission = Permission.query.filter_by(name=data['name']).first()
        if not permission:
            permission = Permission(**data)
            db.session.add(permission)
        else:
            # 更新现有权限
            for key, value in data.items():
                setattr(permission, key, value)

    db.session.commit()


def init_role_permissions():
    """初始化角色-权限关联数据"""
    # 定义角色权限配置
    role_permissions_config = {
        'User': ['FOLLOW', 'COMMENT', 'WRITE'],
        'Moderator': ['FOLLOW', 'COMMENT', 'WRITE', 'MODERATE'],
        'Administrator': [
            'FOLLOW', 'COMMENT', 'WRITE', 'MODERATE', 'ADMIN',
            'VIEW_DASHBOARD', 'MANAGE_USERS', 'MANAGE_CONTENT',
            'SYSTEM_SETTINGS', 'DATA_BACKUP'
        ]
    }

    for role_name, permission_names in role_permissions_config.items():
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            print(f"警告: 角色 {role_name} 不存在，跳过权限分配")
            continue

        # 清空现有权限关联
        role.permissions = []

        # 添加新的权限关联
        for perm_name in permission_names:
            permission = Permission.query.filter_by(name=perm_name).first()
            if permission:
                # 添加到多对多关系
                role.permissions.append(permission)
                # 同时更新位掩码
                role.permissions_bitmask |= permission.value
            else:
                print(f"警告: 权限 {perm_name} 不存在，跳过")

        db.session.add(role)

    db.session.commit()
    print("角色-权限关联初始化完成")


def init_roles():
    """初始化系统角色数据"""
    roles_config = {
        'User': {
            'default': True,
            'otp_required': False,
            'is_protected': False
        },
        'Moderator': {
            'default': False,
            'otp_required': True,
            'is_protected': False
        },
        'Administrator': {
            'default': False,
            'otp_required': True,
            'is_protected': True
        }
    }

    for name, config in roles_config.items():
        role = Role.query.filter_by(name=name).first()
        if not role:
            role = Role(name=name)
            print(f"创建角色: {name}")

        # 设置角色属性
        role.default = config['default']
        role.otp_enabled = config['otp_required']
        role.is_protected = config['is_protected']

        # 生成OTP密钥（如果不存在）
        if not role.otp_secret:
            role.otp_secret = pyotp.random_base32()

        db.session.add(role)

    db.session.commit()
    print("角色数据初始化完成")