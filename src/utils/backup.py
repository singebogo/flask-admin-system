# utils/backup.py
import os
import datetime
import subprocess
from flask import current_app


def create_backup(backup_type='full'):
    """创建数据库备份
    :param backup_type: 'full'|'schema'|'data'
    """
    global cmd
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = os.path.join(current_app.instance_path, 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    db_config = current_app.config['SQLALCHEMY_DATABASE_URI']
    backup_file = os.path.join(backup_dir, f'backup_{timestamp}.sql')

    try:
        # MySQL备份示例
        if db_config.startswith('mysql'):
            cmd = [
                'mysqldump',
                '--single-transaction',
                '--quick',
                '--no-tablespaces',
                f'--result-file={backup_file}',
                db_config.split('://')[1].split('@')[1].split('/')[0],
                db_config.split('/')[-1].split('?')[0]
            ]

            if backup_type == 'schema':
                cmd.append('--no-data')
            elif backup_type == 'data':
                cmd.append('--no-create-info')

        # PostgreSQL备份
        elif db_config.startswith('postgresql'):
            cmd = [
                'pg_dump',
                '-Fc',  # 自定义格式
                '-f', backup_file,
                db_config
            ]
        elif db_config.startswith('sqlite'):
            # 从SQLite URI中提取数据库文件路径
            db_path = db_config.replace('sqlite:///', '')

            # 对于SQLite，备份类型只有full有效
            if backup_type != 'full':
                current_app.logger.warning('SQLite只支持完整备份，将执行完整备份')

            # 创建备份文件路径
            backup_file = os.path.join(backup_dir, f'backup_{timestamp}.db')

            # 使用SQLite的备份命令
            import sqlite3
            source_conn = sqlite3.connect(db_path)
            backup_conn = sqlite3.connect(backup_file)

            with backup_conn:
                source_conn.backup(backup_conn)

            source_conn.close()
            backup_conn.close()

            return backup_file

        subprocess.run(cmd, check=True)
        return backup_file
    except subprocess.CalledProcessError as e:
        current_app.logger.error(f'备份失败: {str(e)}')
        return None