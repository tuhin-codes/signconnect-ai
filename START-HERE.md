# SignConnect V2.7

SignConnect plays **50 recorded isolated ISL glosses** from English, Hindi or Telugu input. The optional voice workflow uses the browser speech service and lets the user edit the transcript before playback. The browser can read confirmed results using an installed voice. The optional 3D player remains a preview.

## Run the included production build

1. Extract the ZIP.
2. Open a terminal in the extracted release folder.
3. Run `python -m http.server 8080 --bind 127.0.0.1 --directory site-build`.
4. Open <http://127.0.0.1:8080>. Text and voice workflows are available immediately. The Sign workspace starts with recognition disabled.

## Build or deploy

The source is in `source/`. Use Node 22.12+ and run `npm ci`, `npm test`, and `npm run build` from there. The build output goes to `dist/`. The ZIP includes the MediaPipe asset needed for offline build preparation. Production camera and microphone access requires HTTPS or localhost.

The optional backend includes a fixed, checksum-verified installer for the upstream **OpenHands INCLUDE BiLSTM**. Its 263 model classes are an experimental inventory. On the independent Bridge panel, the model missed both known samples and accepted 29 of 36 unsupported clips. Use the local browser experiment or the separately enabled backend for research and confirm results manually. The backend requires separate consent before sending video.

The [deployment guide](docs/deployment-v27.md) covers static hosting, optional OpenHands, combined Docker Compose configuration, and the inherited avatar assets. The [evaluation report](docs/evaluation-v27.md) covers controls, comparisons and remaining limitations. The [data collection protocol](docs/collection-protocol-v27.md) describes the next validation study.

## Restore project history

`SignConnect-history.bundle` contains Git history through `v2.7.0`, including the 2.2 import and tags for V2.3–V2.6.

```sh
git clone -b signconnect-v2.7 SignConnect-history.bundle SignConnect
git -C SignConnect log --oneline --decorate -n 8
```

When using the Git clone, copy the bundled `source/ml/assets/hand_landmarker.task` into `SignConnect/ml/assets/` for an offline asset build. The `source/` copy already includes it.
