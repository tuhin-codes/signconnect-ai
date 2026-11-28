# SignConnect 2.3 engineering release

This is a deployable static pilot for isolated ISL signs. The supplied archive was the source of truth for the implementation. The grant proposal and standalone status document were not available in the project archive or the records found during review.

## Audit and changes

| SignConnect 2.2 finding | SignConnect 2.3 change |
| --- | --- |
| Hand geometry and ordering rules emitted labels such as YES or HELLO without a trained ISL classifier. | A trained video-based classifier runs locally over temporal hand landmarks. Low-score outputs and background classes abstain. Suggestions require review before entering history. |
| Text and voice duplicated substring matching, selected the first apparent hit and silently played IDLE for misses. | A single Unicode-aware lexicon matches whole tokens and multiword aliases in order. The interface identifies unsupported input explicitly and waits for the user to choose partial playback. |
| Voice was effectively Chromium-specific and English-only, with limited lifecycle and error handling. | The browser adapter supports English (India), Hindi and Telugu, gives an editable transcript, handles permission and service failures and releases the active session on mode or language changes. |
| Camera loaded JavaScript from an unversioned CDN, handled startup poorly and automatically spoke rule outputs. | The pinned MediaPipe runtime is served same-origin. Camera access is deliberate, the preview is mirrored for display, and tracks are stopped on exit, manual stop and tab hide. Local videos can be processed without opening the camera. Speech is a deliberate action using a local system voice. |
| The avatar player created a new render loop on clip changes, leaked resources, fit a fixed area and repeated forever. | Playback fits the viewport, supports pause and speed, advances when a clip ends and disposes the renderer, animation mixer, models and textures. The original preview assets are opt-in and the default app uses credited ISL recordings. |
| Clickable divs, dead header buttons, and a heuristic chat described as AI. | Native mode buttons, visible focus, a skip link, labeled fields, status announcements, readable history and a responsive workspace. Removed unreachable prototype UI. |
| Conversation items used missing IDs. No retention control or secure hosting configuration. | Stable session IDs, a 100-entry in-memory limit, a clear control, production headers and explicit media privacy notices. |
| No training code, evaluation, test suite, CI, deployment configuration or accurate instructions. | Reproducible model, split manifest, tests, Vercel/container configuration and this documentation. |

## Verification

- The production build, ESLint, nine Node tests and npm dependency audit passed. The dependency audit reported zero advisories at verification time.
- Chromium smoke tests confirmed mobile-width layout, keyboard focus, axe checks on the initial view, sequential video, partial-input handling, Hindi speech-adapter wiring, Telugu text input, conversation clearing, same-origin inference and camera-track cleanup.
- The production browser ran MediaPipe WASM and the trained classifier end to end on an actual local ISL clip. The camera permission, preview, short-capture abstention and teardown were exercised with a replayed camera feed. An additional headless live-window replay produced no suggestion, so positive live-webcam performance is unverified.
- A separate opt-in build rendered the inherited HELLO GLB, completed its animation and removed the WebGL canvas.
- Speech recognition and synthesis adapter tests use deterministic browser service doubles. This verifies locale, transcript and playback calls without sending microphone audio to a provider. Real multilingual service and voice tests require a physical device.
- Vercel and container files are included. Verification used the local production build with the same HTTP security headers. A public Vercel or container deployment was not executed.

## Release boundaries

- Eight isolated known signs. Text and voice output assemble independent lexical demonstrations. ISL grammar, continuous sentence segmentation and general translation remain future work.
- Live window recognition and button capture depend on signer framing and device performance. Real-world quality remains unmeasured. Evaluation includes substantial misses and false accepts.
- The locale selector controls translations, speech recognition locale, synthesis voice choice and key input/output labels. Navigation and supporting help text use English.
- Physical cameras and microphones, installed voices, Android/iOS browsers, Deaf signer comprehension and regional ISL variants require tests with participants and devices. Secure production hosting and its provider configuration require a target domain.
- The original 3D animations have no documented linguistic review and retain visibly limited facial and finger expression. Preview mode uses the supplied 2.2 clips. For public distribution, confirm the rights for any avatar assets separately.
- Default delivery contains hosting configuration. It does not create or publish an external deployment.
- The source package includes a Git bundle with the imported 2.2 baseline tag `signconnect-2.2-import` and upgraded tag `v2.3.0`. The original ZIP was preserved and its SHA-256 is `eed9167e33f7d84340f61f5cf6e4c84da1c6195963e3898ab14913b4f6fad415`.
