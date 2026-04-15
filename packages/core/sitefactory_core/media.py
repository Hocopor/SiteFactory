import mimetypes
import os
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any

from .config import get_settings
from .storage import ensure_project_dirs

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None


def sanitize_filename(name: str) -> str:
    safe = ''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in (name or 'upload.bin').strip())
    return safe[:180] or 'upload.bin'


def infer_asset_type(mime: str = '', filename: str = '') -> str:
    mime = (mime or '').lower()
    filename = (filename or '').lower()
    if mime.startswith('audio/') or filename.endswith(('.ogg', '.oga', '.wav', '.mp3', '.m4a', '.aac')):
        return 'voice'
    if mime.startswith('video/') or filename.endswith(('.mp4', '.mov', '.webm', '.mkv')):
        return 'video'
    return 'image'


def make_project_asset_path(project_slug: str, original_filename: str, revision: int = 1) -> Path:
    dirs = ensure_project_dirs(project_slug)
    safe = sanitize_filename(original_filename)
    stem = Path(safe).stem
    suffix = Path(safe).suffix or mimetypes.guess_extension(mimetypes.guess_type(safe)[0] or '') or '.bin'
    filename = f'{stem}_r{revision}{suffix}'
    return dirs['assets'] / filename


def file_metadata(path: Path, mime: str) -> dict[str, Any]:
    result: dict[str, Any] = {'width': 0, 'height': 0, 'duration_ms': 0, 'size': path.stat().st_size if path.exists() else 0}
    if Image is not None and mime.startswith('image/') and path.exists():
        try:
            with Image.open(path) as img:
                result['width'], result['height'] = img.size
        except Exception:
            pass
    if path.exists() and (mime.startswith('audio/') or mime.startswith('video/')):
        try:
            proc = subprocess.run(
                ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(path)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                result['duration_ms'] = int(float(proc.stdout.strip()) * 1000)
        except Exception:
            pass
        if not result['duration_ms'] and path.suffix.lower() == '.wav':
            try:
                with wave.open(str(path), 'rb') as wf:
                    result['duration_ms'] = int((wf.getnframes() / max(wf.getframerate(), 1)) * 1000)
            except Exception:
                pass
    return result


def create_preview_copy(src: Path) -> Path:
    preview = src.with_name(f'{src.stem}_preview{src.suffix}')
    try:
        shutil.copy2(src, preview)
    except Exception:
        preview = src
    return preview


def describe_asset(asset_type: str, slot_name: str = '', transcript: str = '', description: str = '') -> str:
    bits = [description.strip(), slot_name.strip(), transcript.strip()[:180]]
    text = ' | '.join(part for part in bits if part)
    if text:
        return text
    if asset_type == 'voice':
        return 'Голосовая правка пользователя'
    if asset_type == 'video':
        return 'Видео для лендинга'
    return 'Изображение для лендинга'


def materialize_media_reference(ref: dict[str, Any], out_dir: Path) -> str:
    out_media = out_dir / 'media'
    out_media.mkdir(parents=True, exist_ok=True)
    source_url = (ref.get('source_url') or '').strip()
    local_path = Path(ref.get('path') or '') if ref.get('path') else None
    if source_url and source_url.startswith(('http://', 'https://')) and (not local_path or not local_path.exists()):
        return source_url
    if local_path and local_path.exists():
        safe = sanitize_filename(ref.get('filename') or local_path.name)
        target = out_media / safe
        if not target.exists():
            shutil.copy2(local_path, target)
        return f'media/{target.name}'
    return ''
