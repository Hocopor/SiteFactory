from datetime import datetime
import json

from .models import Run, RunEvent
from .state_machine import validate_transition


TERMINAL_RUN_STATES = {'DONE', 'FAILED_NEEDS_OPERATOR', 'ROLLED_BACK'}


def emit_run_event(db, run: Run, event_type: str, message: str = '', payload: dict | None = None) -> RunEvent:
    event = RunEvent(
        run_id=run.id,
        project_id=run.project_id,
        event_type=event_type,
        status=run.status,
        message=message,
        payload_json=json.dumps(payload or {}, ensure_ascii=False),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def set_run_status(db, run: Run, status: str, message: str = '', payload: dict | None = None) -> RunEvent:
    previous = run.status
    validate_transition(previous, status)
    run.status = status
    if not run.started_at and status not in {'RECEIVED'}:
        run.started_at = datetime.utcnow()
    if status in TERMINAL_RUN_STATES:
        run.completed_at = datetime.utcnow()
    db.commit()
    return emit_run_event(
        db,
        run,
        'status_changed',
        message=message,
        payload={'from': previous, 'to': status, **(payload or {})},
    )
