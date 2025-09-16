from flask import request
from flask_login import current_user

from ..models import Visit

class VisitTracker:
    def __init__(self, app=None):
        if app:
            self.init_app(app)

    def init_app(self, app):
        app.before_request(self.track_visit)

    def track_visit(self):
        if request.path.startswith('/static/'):
            return

        # 排除管理后台的特定路由
        if request.path.startswith('/admin/healthcheck'):
            return

        Visit.record_visit(
            request=request,
            user=current_user if current_user.is_authenticated else None
        )
