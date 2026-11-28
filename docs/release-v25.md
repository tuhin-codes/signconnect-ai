# SignConnect 2.5 verification

## Release behavior

The stable default leaves camera and local-file recognition disabled. The Sign workspace offers **Enable recognition experiment**. Opting in loads the BiLSTM model and permits manual and automatic recognition. Disabling the experiment stops the camera or cancels clip analysis, drops the model reference, clears the suggestion and turns off live suggestions. Text and voice playback remain available when the experiment is disabled. The inference vocabulary remains the eight inherited labels.

The quality gate is intentionally closed. The Amrita regression result improved to 42/45 known clips. The fresh INCLUDE panel returned 6/20 known clips and falsely accepted 14/28 unsupported clips. The 85% known-sign and ≤5% unsupported false-acceptance targets therefore remain unmet on independent data.

## Verification performed

- ESLint, 14 Node tests, the standard production build and a dependency audit with zero listed advisories passed. Node coverage includes real prerecorded landmark parity against Python, invalid model rejection, lack-of-hand abstention and existing language functions.
- Headless Chromium started with recognition disabled and made no model request before opt-in. It recognized SORRY automatically through a replayed camera stream and recognized the same sign through a local video file. It tested time-limited capture abstention and track shutdown on disabling the experiment.
- Chromium tested 360 px mobile-width layout, keyboard focus, automated axe checks on the initial screen, same-origin media requests, timeline cleanup, language selection and English/Hindi/Telugu speech routing with browser service doubles. The optional 3D build loaded and completed the inherited HELLO animation and released its WebGL canvas.
- No speech-provider authentication or real microphones, installed voices, physical cameras, mobile hardware or Deaf signer sessions were available. No public deployment was performed. Vercel and Docker configurations are included. Production verification used the locally served static build with the configured headers.

## Runtime and artifacts

- Browser research weights are **419,437 bytes** on disk before HTTP compression. The pinned tracking asset is about 7.46 MiB. The site serves either a SIMD WASM binary of about 9.13 MiB or its fallback of about 9.01 MiB. Both are in the prebuilt site for compatibility. The optional avatar assets are excluded from the standard static build.
- The research classifier runs locally in JavaScript after the MediaPipe tracker. In the final Chromium run, 48 landmark steps measured 49.55 ms median and 70.09 ms p95. Four classifier calls measured 0.85 ms median and 2.54 ms p95. These timings exclude camera permission, model loading, media decoding and time spent waiting for a segment. The sampled renderer JavaScript heap was 8.34 MiB. A browser heap sample excludes WASM, GPU and decoder memory, so it is not the application's total RAM use.
- The package contains a Git bundle retaining the uploaded 2.2 tag, V2.3.0, V2.4.0 and V2.5.0. The seeded tracking asset is hash-verified as part of building. If it is absent from a Git checkout the build downloads the upstream asset.

Read the [research findings](research-v25.md), [evaluation](evaluation-v25.md) and [data provenance](datasets-v25.md).
