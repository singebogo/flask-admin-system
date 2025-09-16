import os
from .config import Config


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite://'

    DEBUG_TB_INTERCEPT_REDIRECTS = False  # 默认值，可显式声明