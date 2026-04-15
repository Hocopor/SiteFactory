from __future__ import annotations

import json
from typing import Any

from .models import AuditLog


def log_audit(db, action: str, entity_type: str = '', entity_id: str = '', actor_type: str = 'system', actor_id: str = '', actor_label: str = '', metadata: dict[str, Any] | None = None) -> AuditLog:
    entry = AuditLog(
        actor_type=actor_type,
        actor_id=str(actor_id or ''),
        actor_label=(actor_label or '')[:255],
        action=action[:80],
        entity_type=entity_type[:80],
        entity_id=str(entity_id or '')[:120],
        metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def actor_from_identity(identity: dict | None) -> tuple[str, str, str]:
    if not identity:
        return ('system', '', '')
    if identity.get('type') == 'session':
        return ('user', str(identity.get('user_id', '')), identity.get('username', ''))
    if identity.get('type') == 'api_token':
        return ('api_token', '', 'admin_api_token')
    return ('system', '', '')
