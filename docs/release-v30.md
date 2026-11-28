# V3.0 verification

## Working flows

- Search across English, Hindi and Telugu aliases in the 103-gloss local dictionary, filter by category, preview the credited video, or insert an entry into text/voice-to-sign input. The 104 bundled recordings include the alternate Hello sample. Text and voice convert matched input tokens into an ordered playback sequence; unknown input is visible and partial playback requires a choice.
- Select either on-device model or the optional server experiment in one recognition workspace. Maintain separate permission gates for camera access and server video processing. Each engine uses the same review UI. A person can choose a ranked alternative when present, write a correction, confirm a sign, or skip it. Explicit abstentions display as Unknown sign.
- Assemble confirmed entries with typed text, edit or remove entries, and save or speak the reviewed message. English, Hindi and Telugu entries retain their locales so speech selects the matching installed local voice for each consecutive segment. The application never speaks just because a model returns a result.
- Browse and play the default library and optional 3D preview. Camera and uploads are stopped when the current workspace is left or consent is revoked. Conversation entries and settings are stored only for the current session.

## Validation

- ESLint and 19 JavaScript tests passed. The static and combined production builds passed. Tests checked the supported catalog, localization, real landmark fixtures and recorded assets.
- Chromium tests passed for mobile layout, keyboard focus, automated accessibility checks, dictionary search and playback, supported and unsupported input, English/Hindi/Telugu speech adapter flows, message edits and draft confirmation, camera shutdown, real prerecorded on-device camera and saved-video inference, and the optional WebGL avatar.
- The real server recognized Fish on a saved video, passed the request through the same-origin proxy and returned ranked candidates. During automatic replay, it mislabeled Fish as Brown. The regression test checks the live server request and cleanup, not the accuracy of its advice. Controlled API-response tests separately verify reviewing an alternative, manual editing, clearing the draft and no automatic speech.
- The standalone startup returned the built site and served video byte ranges with the security headers. Docker Compose v2.39.4 validated the configuration. Docker image builds and container launch were not executed in this environment because no Docker daemon was available.
- Physical phones, webcams, microphone input accuracy and speaker playback were not exercised. The new BERT and two-model consensus results did not justify a replacement runtime or stable assistive claim. See [research and evaluation](research-v30.md).

The independent validation plan remains the [30-signer protocol](collection-protocol-v27.md). The release preserves earlier model weights, evaluation artifacts and Git tags.
