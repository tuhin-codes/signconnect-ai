# Build, test and deploy SignConnect V2.7

## Static deployment

Use Node 22.12 or newer. From the source tree:

```sh
npm ci
npm run lint
npm test
npm run build
npm run preview -- --host 127.0.0.1
```

Host `dist/` at the site root over HTTPS. `Dockerfile`, `deploy/nginx.conf` and `vercel.json` provide static hosting options with security headers. The static build keeps camera and local video on-device and serves the tracker runtime, model weights and playback clips from the same origin. The backend experiment does not appear in the default build.

```sh
docker build -t signconnect:2.7.0 .
docker run --rm -p 127.0.0.1:8080:8080 signconnect:2.7.0
```

## Optional OpenHands prototype

Use Python 3.12, FFmpeg on PATH, and a CPU environment with the required MediaPipe wheel. The checkpoint installer verifies the archive and metadata digests before it extracts numeric tensors or class labels. It takes about 20 MB of public downloads and writes about 6.3 MiB of runtime tensors. You may supply the two original upstream ZIPs to `--archives` if your machine has no direct download access.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0
python -m pip install -r server/requirements.txt
python -m server.checkpoint server/models
python -m uvicorn server.app:app --host 127.0.0.1 --port 8740 --no-access-log
```

In another terminal, build and serve the optional backend frontend through the same-origin local proxy:

```sh
VITE_ENABLE_SERVER_RECOGNITION=1 npm run build -- --outDir dist-full
SIGNCONNECT_DEV_PROXY=1 npm run preview -- --host 127.0.0.1 --outDir dist-full
```

Select **Server (OpenHands experiment)** in the Sign workspace. The experiment waits for consent and offers live 2.8-second windows, manual capture, and saved MP4, MOV or WebM clips. Some MP4/MOV encoders write indexing metadata at the end and require a fast-start remux for the memory-only decoder. Remux a compatible file with `ffmpeg -i input.mp4 -c copy -movflags +faststart output.mp4`.

On Docker hosts, install the checkpoint first and run `docker compose up --build`. Compose binds the web service to loopback and keeps the Python port internal. Put a trusted HTTPS reverse proxy in front of the web service for remote access. Use an isolated environment with request logging disabled for video payloads and authenticate a private research deployment at the edge. The combined configuration limits upload size and decode time, does not buffer video to disk in Nginx, and rejects concurrent inference requests while the single CPU tracker is busy. The application does not retain submitted video. Deployed infrastructure should be configured to honor that policy.

## 3D preview

Set `VITE_ENABLE_AVATAR_PREVIEW=1` when building, optionally alongside the server flag. Choose **3D avatar preview** under Display. This enables inherited animation demonstrations from the project owner's V2.2 archive. Their rights and linguistic fidelity need separate sign-off before public use. The standard deployment uses recorded ISL clips.

## Tests

```sh
python -m pip install -r tests/browser-requirements.txt
python -m playwright install chromium
python tests/browser_smoke.py
python tests/browser_smoke.py --avatar --dist dist-full
python tests/server_browser.py
```

The final command needs `dist-full` with the server flag and the installed checkpoint. Use `CHROMIUM_EXECUTABLE` to select a system Chromium. The server test starts and stops its own backend. Camera tests replay real recordings through Chromium's virtual camera. Speech tests cover the browser API adapters with controlled transcripts and voice fixtures. Linux Chromium and build checks do not establish real handset, microphone, installed speaker voice or camera performance. Docker image builds require a Docker engine.
