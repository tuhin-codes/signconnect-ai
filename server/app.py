"""Same-origin, one-job-at-a-time service for opt-in recorded video inference."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .openhands import Engine, MAX_BYTES

ENGINE = None
JOB = Lock()


@asynccontextmanager
async def lifespan(_app):
    global ENGINE
    import torch
    torch.set_num_threads(2)
    path = Path(os.environ.get('SIGNCONNECT_MODEL_DIR', 'server/models'))
    if (path / 'include-state.pt').is_file() and (path / 'include-classes.json').is_file():
        ENGINE = Engine(path)
    try:
        yield
    finally:
        if ENGINE is not None:
            ENGINE.close()
            ENGINE = None


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get('/api/recognition/status')
def status():
    return {'available': ENGINE is not None, 'model': 'OpenHands INCLUDE BiLSTM', 'classes': 263}


@app.post('/api/recognition/predict')
async def predict(request: Request):
    if ENGINE is None:
        raise HTTPException(503, 'The optional recognition checkpoint is unavailable.')
    # A non-simple header prevents invocation by a cross-site form submission.
    if request.headers.get('x-signconnect') != 'explicit-video-consent':
        raise HTTPException(403, 'Explicit video transmission consent is required.')
    if not request.headers.get('content-type', '').startswith(('video/', 'application/octet-stream')):
        raise HTTPException(415, 'Choose an MP4, MOV or WebM video.')
    size = request.headers.get('content-length')
    if size is not None and (not size.isdecimal() or int(size) > MAX_BYTES):
        raise HTTPException(413, 'Choose a video no larger than 15 MB.')
    if not JOB.acquire(blocking=False):
        raise HTTPException(429, 'The recognition service is busy. Try again in a moment.')
    try:
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, 'Choose a video no larger than 15 MB.')
            data.extend(chunk)
        try:
            return await run_in_threadpool(ENGINE.predict, bytes(data))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    finally:
        JOB.release()
