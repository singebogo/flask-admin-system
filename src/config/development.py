import os
from .config import Config


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = True
    OTP_TEST_CODE = '123456'  # 开发环境固定验证码

    RECAPTCHA_PUBLIC_KEY = '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI'  # 站点key
    RECAPTCHA_PRIVATE_KEY = '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe'  # 密钥
    RECAPTCHA_PARAMETERS = {'theme': 'light'}  # 可选配置
    # 开发环境禁用验证码
    # RECAPTCHA_ENABLED = not os.environ.get('FLASK_DEBUG')
    # 或者基于条件启用
    RECAPTCHA_ENABLED = True  # 始终启用
    SQLALCHEMY_RECORD_QUERIES = True

    DEBUG_TB_INTERCEPT_REDIRECTS = False  # 默认值，可显式声明

    SQLALCHEMY_DATABASE_URI =  os.getenv('DATABASE_URL') or \
                                                        'mysql+pymysql://root:123456@localhost:3306/flask_admin_system_dev?charset=utf8mb3'
