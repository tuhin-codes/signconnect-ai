# SignConnect 2.4 engineering release

V2.4 is an eight-sign development pilot. The live recognition pipeline was repaired. The recorded recognition and unsupported-sign results remain below the engineering targets.

## Audit and implementation

| V2.3 behavior | V2.4 change |
| --- | --- |
| Python performed independent per-frame detection. The browser used a different stateful tracking graph. | Python and the browser use MediaPipe 0.10.21, the same SHA-verified Hand Landmarker Float16 v1 and VIDEO mode, with matching detection, presence and tracking parameters. |
| The capture sampling clock used animation timing, and local video used a different step count. | The camera uses video presentation timestamps through `requestVideoFrameCallback` with a fallback. Local clips seek using a 12 Hz target. Offline input also targets 12 Hz. Processing drops stale frames under load instead of queuing them. |
| Thresholds were tied to a count of surviving windows, which gave few or no opportunities in slow replay. | Automatic candidates start with hand evidence, terminate on a bounded pause or timeout, and can also fire after repeated agreement. The algorithm requires usable evidence rather than a fixed number of trimmed subwindows. |
| Raw illumination- and framing-dependent landmark positions and point ordering shifted across platforms. | Both extractors preserve aspect ratio, use tracker-reported hand categories, resolve same-category duplicates by confidence, and normalize wrist movement and finger shape by median palm size. The displayed video can mirror without flipping the incoming frame sent to the model. A real-clip feature parity test compares Python and JavaScript. |
| The classifier accepted a comparatively small set of unsupported classes. | New, disjoint unsupported gloss partitions were added. The candidate operating point was picked on validation only. The same thresholds were used for both holdouts and both browser entry points. Held-out unsupported false acceptance remains high. |
| Recognition and conversation workflows shared no performance telemetry. | Browser timing uses local User Timing measures for landmark and classifier steps. Entries are cleared after emission and do not contain landmarks or text. There is no analytics endpoint. |

## Test and deployment boundaries

- Live replay is a real camera API stream sourcing a recorded ISL clip through Chromium's file-backed video device. The app runs the actual WASM tracker and trained temporal classifier on those frames. It verifies one sign and exercises automatic streaming, but does not establish general live recognition or physical-device accuracy.
- Uploaded local videos are read in the browser. Confirmation remains required before adding a suggestion to history. Speech is a separate deliberate action.
- Speech integration checks verify English, Hindi and Telugu adapter routing and synthesized-output calls using browser service doubles. Installed OS voices and real microphone-provider recognition require device and human participation.
- Phone-width layout, keyboard focus, automated axe rules on the initial view, media privacy, resource cleanup and same-origin requests are part of the smoke suite. Android and iOS hardware were unavailable.
- Deployment configuration is included for Vercel and Docker. Verification serves the production static build locally using the configured headers. No public deploy target was used.
- V2.3.0 and the original 2.2 import remain in the complete Git bundle. Existing avatar assets and the opt-in preview are preserved.

## Measured browser verification

- The clean production build, ESLint, all 12 Node tests and the dependency audit passed. The audit listed zero advisories at verification time.
- The opt-in 3D build loaded the HELLO GLB in Chromium, completed its animation and disposed of the WebGL canvas.
- The shipped MLP recognized SORRY through the automatic camera replay path and the local-file path. Chromium confirmed camera track shutdown on a mode switch.
- On headless Chromium 158 in this environment, the final clean build measured 51.10 ms median and 75.00 ms p95 over 47 landmark steps. Four classifier calls measured about 1.80 ms median and p95. A prior run measured 60.90 ms median and 103.40 ms p95 for the tracker over 48 steps. These are small local smoke samples, collected during the two integration workflows. They exclude the time spent waiting for a sign segment.
