# Startup, deployment and tests

## Start in one command

From the extracted release directory with Node.js installed, run `node start.mjs`, then open <http://127.0.0.1:8080>. The release serves the included production build with no dependency installation. Video bytes, range requests, security headers, and model assets are served from the same origin. This lightweight loopback server is for local demonstrations.

From a source checkout, `npm start` builds the project if no `dist/` exists and starts the same loopback server. A source checkout needs Node 22.12+ and network access to install npm dependencies. The ZIP contains the 7.8 MB Hand Landmarker asset. Set the `PORT` environment variable to choose another local port.

## Combined frontend and optional Python backend

Run in the extracted `source/` directory:

```sh
docker compose up --build
```

Docker and Compose are required. Compose uses a one-time checkpoint setup service, validates the official download, stores the numeric tensors and class mapping in a named volume, and mounts that volume read-only into the inference service. The Python port stays internal. The web listener binds to loopback. For remote deployment, proxy the site through HTTPS and put the experimental backend behind an access control suitable for a private evaluation. Limit request logs to metadata and preserve the server’s no-retention handling.

For a direct Python installation, choose Python 3.12 with FFmpeg on PATH:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0
python -m pip install -r server/requirements.txt
python -m server.checkpoint server/models
python -m uvicorn server.app:app --host 127.0.0.1 --port 8740 --no-access-log
```

Use a second terminal for the same-origin development proxy:

```sh
npm ci
VITE_ENABLE_SERVER_RECOGNITION=1 npm run build -- --outDir dist-full
SIGNCONNECT_DEV_PROXY=1 npm run preview -- --host 127.0.0.1 --outDir dist-full
```

Use `VITE_ENABLE_AVATAR_PREVIEW=1` at build time to enable the optional avatar. The combined deployment excludes avatar preview files by default. The inherited 3D content is unverified as ISL and its rights should be confirmed before public distribution.

The backend accepts consented short MP4, WebM and MOV files, bounds payload size and processing time and keeps incoming media in memory. If an MP4 has nonstreamable index metadata, remux with `ffmpeg -i input.mp4 -c copy -movflags +faststart output.mp4` before upload. The browser can decline unsupported cases through the review interface. The backend research model does not establish validated automatic recognition or continuous translation.

## Build and validate

```sh
npm ci
npm run lint
npm test
npm run build
python -m pip install -r tests/browser-requirements.txt
python -m playwright install chromium
python tests/browser_smoke.py
VITE_ENABLE_SERVER_RECOGNITION=1 VITE_ENABLE_AVATAR_PREVIEW=1 npm run build -- --outDir dist-full
python tests/browser_smoke.py --avatar --dist dist-full
python tests/server_browser.py
docker compose config --quiet
```

Server tests require the verified checkpoint already set up at `server/models` or a `SIGNCONNECT_MODEL_DIR` override. They boot and stop the actual FastAPI service and serve the built frontend through a proxy. Set `CHROMIUM_EXECUTABLE` to test with an installed Chromium executable. Speech adapters use controlled voice fixtures. Camera coverage uses genuine ISL recordings through Chromium virtual-device replay.

For static hosting with a container use the repository `Dockerfile`, or use `vercel.json` for the static web build. Local microphone and camera permissions require localhost or an HTTPS origin. The 3D replay is opt-in. Historical deployments and evaluations remain documented in the repository.
