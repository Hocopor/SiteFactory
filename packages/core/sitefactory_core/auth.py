from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from .config import get_settings
from .models import SessionToken, User


SESSION_TTL_DAYS = 30


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def seed_default_user(db: Session) -> None:
    settings = get_settings()
    username = settings.admin_username.strip()
    password = settings.admin_password.strip()
    if not username or not password:
        return
    user = db.query(User).filter_by(username=username).first()
    if user:
        return
    user = User(username=username, password_hash=_hash_password(password), is_active=True)
    db.add(user)
    db.commit()


def authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
    user = db.query(User).filter_by(username=username).first()
    if not user or not user.is_active:
        return None
    if user.password_hash != _hash_password(password):
        return None
    return user


def create_session(db: Session, user: User, user_agent: str = '', ip_address: str = '') -> SessionToken:
    token = secrets.token_urlsafe(48)
    session = SessionToken(
        user_id=user.id,
        token=token,
        user_agent=(user_agent or '')[:500],
        ip_address=(ip_address or '')[:120],
        expires_at=datetime.utcnow() + timedelta(days=SESSION_TTL_DAYS),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_user_by_token(db: Session, token: str) -> Optional[User]:
    session = db.query(SessionToken).filter_by(token=token, revoked=False).first()
    if not session:
        return None
    if session.expires_at and session.expires_at < datetime.utcnow():
        session.revoked = True
        db.commit()
        return None
    return db.query(User).filter_by(id=session.user_id, is_active=True).first()


def revoke_session(db: Session, token: str) -> None:
    session = db.query(SessionToken).filter_by(token=token).first()
    if session:
        session.revoked = True
        db.commit()
