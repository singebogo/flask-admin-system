import os


class Config:
    # 基本配置
    SECRET_KEY = os.getenv('SECRET_KEY') or 'hard-to-guess-string'
    DEBUG = False
    TESTING = False

    # 数据库配置
    #SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL') or 'sqlite:///' + os.path.join(basedir, 'data.sqlite')
    SQLALCHEMY_DATABASE_URI =  os.getenv('DATABASE_URL') or \
                                                        'mysql+pymysql://root:123456@localhost:3306/flask_admin_system_dev?charset=utf8mb3'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # MySQL 特定配置
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
        'connect_args': {
            'connect_timeout': 10
        }
    }
    # 邮件配置
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.googlemail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '587'))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')

    LOGIN_FAILURE_WINDOW = 15 * 60  # 统计最近15分钟内的失败尝试
    LOGIN_FAILURE_THRESHOLD = 3  # 3次失败后显示验证码
    LOGIN_LOCKOUT_THRESHOLD = 5  # 5次失败后暂时锁定
    CACHE_DEFAULT_TIMEOUT = 300  # 缓存默认过期时间



    # 分页设置
    POSTS_PER_PAGE = 20


