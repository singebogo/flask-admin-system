import os
import urllib.parse
from .config import Config

class ProductionConfig(Config):
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    DEBUG = False
    DEBUG_TB_ENABLED = False
    DEBUG_TB_INTERCEPT_REDIRECTS = False  # 默认值，可显式声明

    # 解析数据库URL（处理特殊字符）
    db_url = os.getenv('DATABASE_URL')
    if db_url:
        # 处理URL中的特殊字符
        if 'mysql+pymysql://' in db_url:
            parsed = urllib.parse.urlparse(db_url)
            # 重新构建URL确保密码正确编码
            db_url = f"mysql+pymysql://{parsed.username}:{urllib.parse.quote(parsed.password)}@{parsed.hostname}:{parsed.port}{parsed.path}"
            if parsed.query:
                db_url += f"?{parsed.query}"

    SQLALCHEMY_DATABASE_URI = db_url

    # 生产环境数据库配置
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 20,
        'max_overflow': 10,
        'pool_timeout': 30,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
        'connect_args': {
            'connect_timeout': 10,
            'ssl': {'ca': '/path/to/ca-cert.pem'}  # SSL连接
        }
    }

    # 关闭修改跟踪
    SQLALCHEMY_TRACK_MODIFICATIONS = False