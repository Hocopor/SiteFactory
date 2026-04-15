import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse

app = FastAPI(title='Site Factory STT')
MODEL = None
MODEL_ERROR = None

try:
    from faster_whisper import WhisperModel
    MODEL = WhisperModel(os.getenv('STT_MODEL', 'small'), device=os.getenv('STT_DEVICE', 'cpu'), compute_type=os.getenv('STT_COMPUTE_TYPE', 'int8'))
except Exception as exc:
    MODEL_ERROR = str(exc)


@app.get('/health')
def health():
    return {'status': 'ok', 'model_loaded': MODEL is not None, 'error': MODEL_ERROR}


@app.post('/transcribe')
async def transcribe(file: UploadFile = File(...)):
    if MODEL is None:
        return JSONResponse({'status': 'unavailable', 'text': '', 'error': MODEL_ERROR}, status_code=503)
    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename or 'audio.wav').suffix or '.wav') as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        segments, info = MODEL.transcribe(tmp_path, vad_filter=True)
        text = ' '.join(segment.text.strip() for segment in segments).strip()
        return {'status': 'ok', 'language': getattr(info, 'language', None), 'text': text}
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
