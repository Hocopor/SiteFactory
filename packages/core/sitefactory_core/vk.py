from dataclasses import dataclass, field
from typing import Any

from .config import get_settings


@dataclass
class VKAttachment:
    kind: str
    url: str = ''
    filename: str = ''
    mime: str = ''
    description: str = ''


@dataclass
class VKIncomingMessage:
    text: str
    peer_id: int | None = None
    from_id: int | None = None
    conversation_message_id: int | None = None
    attachments: list[VKAttachment] = field(default_factory=list)



def validate_vk_payload(payload: dict) -> bool:
    settings = get_settings()
    expected = settings.vk_secret_token.strip()
    if not expected:
        return True
    return payload.get('secret') == expected


def _pick_photo_url(photo: dict[str, Any]) -> str:
    sizes = photo.get('sizes') or []
    if not sizes:
        return ''
    best = max(sizes, key=lambda item: (item.get('width', 0) * item.get('height', 0), item.get('type', '')))
    return best.get('url') or ''


def parse_attachments(message: dict[str, Any]) -> list[VKAttachment]:
    parsed: list[VKAttachment] = []
    for attachment in message.get('attachments') or []:
        atype = attachment.get('type')
        obj = attachment.get(atype) or {}
        if atype == 'photo':
            url = _pick_photo_url(obj)
            if url:
                parsed.append(VKAttachment(kind='image', url=url, filename=f'vk_photo_{obj.get("id", "")}.jpg', mime='image/jpeg', description='Фото из VK'))
        elif atype == 'doc':
            ext = (obj.get('ext') or '').lower()
            url = obj.get('url') or ''
            if ext in {'ogg', 'mp3', 'wav', 'm4a'} and url:
                parsed.append(VKAttachment(kind='voice', url=url, filename=obj.get('title') or f'vk_voice.{ext}', mime=f'audio/{ext}', description='Голосовое из VK'))
            elif url:
                parsed.append(VKAttachment(kind='document', url=url, filename=obj.get('title') or 'vk_doc', mime='application/octet-stream', description='Документ из VK'))
        elif atype == 'audio_message':
            url = obj.get('link_ogg') or obj.get('link_mp3') or ''
            if url:
                parsed.append(VKAttachment(kind='voice', url=url, filename=f'vk_audio_message_{obj.get("id", "")}.ogg', mime='audio/ogg', description='Audio message из VK'))
        elif atype == 'video':
            image = obj.get('image') or []
            thumb = max(image, key=lambda item: item.get('width', 0) * item.get('height', 0)).get('url') if image else ''
            player = obj.get('player') or thumb
            if player:
                parsed.append(VKAttachment(kind='video', url=player, filename=f'vk_video_{obj.get("id", "")}.txt', mime='video/mp4', description='Видео из VK'))
    return parsed


def parse_vk_message(payload: dict) -> VKIncomingMessage | None:
    if payload.get('type') != 'message_new':
        return None
    obj = payload.get('object') or {}
    message = obj.get('message') or {}
    return VKIncomingMessage(
        text=(message.get('text') or '').strip(),
        peer_id=message.get('peer_id'),
        from_id=message.get('from_id'),
        conversation_message_id=message.get('conversation_message_id'),
        attachments=parse_attachments(message),
    )
