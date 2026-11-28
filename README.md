# SignConnect 2.6 cross-dataset research release

SignConnect supports eight isolated Indian Sign Language signs through a browser-based camera, text and voice workspace. It continues the tagged SignConnect 2.5.0 React/Vite build and keeps its Three.js avatar assets for private preview.

## Run and verify

Requirements are Node.js 22.12 or newer and npm. An HTTPS origin is required for device access outside localhost. The default web build needs no service keys or backend. Its build checks a pinned Google Hand Landmarker asset, downloading it if the local copy is absent.

```bash
npm ci
npm run dev
npm run lint
npm test
npm run build
npm run preview
```

Use the localhost URL printed by Vite. For a reproducible browser check of the production output:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r tests/browser-requirements.txt
python -m playwright install chromium
python tests/browser_smoke.py
```

The browser check also needs FFmpeg on PATH. To verify the opt-in preview, build with `VITE_ENABLE_AVATAR_PREVIEW=1 npm run build -- --outDir dist-avatar` then run `python tests/browser_smoke.py --avatar`. Use `CHROMIUM_EXECUTABLE=/path/to/chromium` to override the downloaded browser.

## Communication workflows

| Mode | How it works |
| --- | --- |
| Sign to text and speech | Start the camera. Capture one sign or enable live suggestions. Open “Recognize a local video clip” to process a recording without using the camera. Confirm the output before adding it to the conversation. Use the speak button to play it with an installed local voice. |
| Text to sign | Pick English, Hindi or Telugu. Enter supported words or phrases and play the corresponding ISL videos. Unmatched words are shown below the controls. |
| Voice to sign | Enable the browser speech service, speak and review or edit the transcript. Play the matching ISL videos. If speech is unavailable, enter text directly. |
| 3D preview | Runs the inherited clips with sequential playback, adjustable speed and pause/resume. Use locally after confirming asset rights. The movements have not been validated as ISL. |

Camera and local-file recognition require **Enable recognition experiment** in every Sign workspace session. The V2.6 experiment recognizes four shared glosses. The eight-sign V2.5 experiment remains selectable. Obtain suggestions only after enabling an experiment, and verify any suggestion before use. The recorded-sign playback vocabulary is preserved. Text and voice workflows remain available independently.

The vocabulary includes hello, thank you, sorry, stop, study, today, welcome and night. These are fixed lexical equivalents. Natural ISL grammar, open-vocabulary speech translation and continuous sentence recognition are outside the current scope.

Browser speech support varies by device, language and installed OS voices. SignConnect restricts synthesis to local voices. With your permission, the browser speech recognition service may process microphone audio off-device. Camera frames are processed on-device and conversation history stays in page memory.

## Deploy

- **Vercel** builds `dist` using the root `vercel.json`. The root of the repository is the project directory.
- **Container** builds the same static site. Run `docker build -t signconnect:2.6.0 .` and `docker run --rm -p 8080:8080 signconnect:2.6.0`. Use an HTTPS reverse proxy for non-local access.
- **Other hosts** can serve `dist/` over HTTPS. Apply the headers in `deploy/security.json`, serve MP4 with byte-range support and WebAssembly as `application/wasm`.
- **Private 3D preview** uses `VITE_ENABLE_AVATAR_PREVIEW=1 npm run dev` or the same variable with `npm run build`. The default build excludes the inherited GLBs.

## Source and evidence

- [2.6 engineering and verification report](docs/release-v26.md)
- [2.6 experimental results and reproduction](docs/evaluation-v26.md)
- [Dataset and asset attribution](public/ATTRIBUTION.md)
- [Machine-readable final V2.6 evaluation](docs/final-evaluation-v26.json)
- [Opt-in browser model weights](public/models/isl-v26-research.json)
