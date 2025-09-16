# app/views/logs.py
import time

from flask import Response, jsonify, Blueprint
import json
from ..models import ActivityLog

logs_bp = Blueprint('stream_logs', __name__, url_prefix='/stream_logs')


@logs_bp.route('/stream-logs')
def stream_logs():
    def generate():
        last_id = ActivityLog.query.order_by(ActivityLog.id.desc()).first().id or 0
        while True:
            logs = ActivityLog.query.filter(ActivityLog.id > last_id).all()
            for log in logs:
                last_id = log.id
                yield f"data: {json.dumps({'time': log.created_at.isoformat(),'user': log.user.email if log.user else 'system','action': log.activity_type})}"
            time.sleep(1)
    return Response(generate(), mimetype='text/event-stream')