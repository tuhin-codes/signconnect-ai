# V2.6 release, deployment and reproduction

## Application behavior and tests

- The default is camera and clip recognition disabled. Users can opt in either to the V2.6 four-gloss experiment or the unchanged V2.5 eight-gloss model. The selector is locked while an experiment runs. Change profiles after disabling the experiment. Suggestions require review. V2.6 requires two agreeing live windows before emitting.
- The production build, ESLint, 16 automated Node tests and the dependency audit passed. The browser runtime's V2.6 probabilities matched the Python implementation on real landmark features.
- Chromium verified opt-in before model download, replayed **Hello** through the live camera stream, recognized the same sign from the local demo clip, abstained on the unsupported **Sorry** clip, and stopped the camera on disable. The legacy profile also passed its SORRY replay and clip checks. The optional avatar build and playback test passed.
- Existing 360-pixel mobile-width layout, English/Hindi/Telugu speech adapters, text and recorded sign playback, keyboard focus, same-origin model requests and session privacy were exercised. Speech tests used browser service doubles. Physical camera, microphone and mobile-device behavior remain unverified. No hosted deployment was performed.
- In the V2.6 Chromium fixture run, 89 tracker calls measured 49.30 ms median and 81.60 ms p95. Five classifier calls measured 1.00 ms median and 5.04 ms p95. The JS heap sample was 9.21 MiB, excluding WASM, decoder and GPU memory. Segment wait, camera permission, load and audio are outside the timing. The experimental weights are 388,510 bytes before compression. The pinned MediaPipe task and self-hosted WASM remain the larger runtime components.

## Reproduce

Install Python 3.12, Node 22.12 or later, and FFmpeg. Python dependencies are pinned in `ml/requirements-v25.txt`. The asset installer verifies the official tracker before building. The [Amrita source setup and initial MediaPipe extraction](evaluation-v24.md) still apply.

```bash
python -m pip install -r ml/requirements-v25.txt
npm ci
npm run prebuild
python ml/acquire_v26.py include /data/include-v26 \
  --exclude docs/include-external-manifest.csv docs/include-v25-final-manifest.csv
python ml/landmarks_v24.py /data/include-v26/manifest.csv \
  ml/assets/hand_landmarker.task /data/include-v26-cache --jobs 4
python ml/data_v26.py /data/amrita/manifest.csv /data/amrita-cache \
  /data/include-v26/manifest.csv /data/include-v26-cache /data/development.csv /data/quality.json \
  --regressions docs/include-external-manifest.csv docs/include-v25-final-manifest.csv
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python ml/train_v26.py /data/development.csv \
  /data/amrita-cache /data/include-v26-cache public/models/isl-v25-research.json /data/v26-models
```

The academic-only final corpus can be recreated with `python ml/acquire_v26.py isl500 /data/isl500-final`. It pins the publisher revision and selects only the 150 predefined items. Build landmark caches with `ml/landmarks_v24.py`. Run `python ml/evaluate_v26.py freeze --help` and `python ml/evaluate_v26.py evaluate --help` for separate freeze and scoring commands. The scorer verifies the model and test membership fingerprints. For published results, use the shipped frozen JSON and model. For a new experiment, keep its final panel sealed until selection and calibration finish. To rerun stream and prototype diagnostics, use `ml/diagnostics_v26.py`. The CSLTR diagnostic inputs can be acquired with `ml/acquire_csltr_v26.py`. The two single-source checkpoint arms are included under `ml/weights/` for the leave-one-source-out reproduction.

Deploy with the included Vercel or Docker configuration or serve the shipped static site via HTTPS and headers in `deploy/security.json`. The site needs no backend or model service. The complete available history bundle includes V2.3, V2.4 and V2.5 tags alongside V2.6.
