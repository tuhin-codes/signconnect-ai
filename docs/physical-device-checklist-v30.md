# SignConnect V3.0 physical-device checklist

Use the public demo for frontend checks and a private HTTPS or localhost deployment for the optional Python server. This is a checklist for future testing. It does not record results already obtained.

Record device, OS, browser/version, site URL, date, selected language, connection, model, camera orientation, result and evidence for each run. Use Pass, Fail, or Blocked with a reason. For speech, record whether the voice or browser provider was installed or available. Use a test phrase and consented participants. Do not collect or share recognizable video unless participants have explicitly agreed.

## Suggested device coverage

| Device | Browser | Accessibility check |
| --- | --- | --- |
| Android handset | Chrome | TalkBack, portrait and landscape, text enlargement |
| iPhone | Safari | VoiceOver, portrait and landscape, page zoom |
| Windows laptop with a real webcam | Chrome or Edge | Keyboard only, Windows Narrator or NVDA, 200% zoom |
| macOS laptop, when available | Safari | VoiceOver, keyboard, local speech voices |

Run the relevant browser test even if another browser on the same device has passed. Treat speech-provider and voice differences as explicit findings.

## Checklist

- [ ] **Start and load.** Open the public URL and the extracted build on localhost. Verify heading, dictionary, conversation tools and media load. Record a cold load on Wi-Fi and a slower connection. Refresh once and confirm the document clearly returns to a new session.
- [ ] **Navigation and accessibility.** Use only the keyboard or screen reader to navigate from the skip link through mode buttons, language, search, preview controls and message builder. At the smallest viewport and 200% zoom, labels and controls should remain understandable and operable. Verify focus is visible, accessible names match controls, changes in search and inference status are announced, and nothing traps focus.
- [ ] **Video playback.** Locate Hospital in all three scripts. Play it, pause it, resume it and seek with playback controls. Play the alternate Hello clip. Repeat a sequence at 1× and 0.5×, rotate during playback, and try seeking over a slow connection. Record whether the public host waits for a full clip download.
- [ ] **Text in all languages.** Run English `Hello, thank you`, Hindi `डॉक्टर बस`, and Telugu `నమస్తే ధన్యవాదాలు`. Confirm ordered isolated clips. Add an unknown token and verify partial playback waits for user approval. Confirm the original typed input and the draft remain editable.
- [ ] **Speech in.** Allow and deny microphone permission on separate attempts. For each available locale, speak its test phrase, review the transcript, correct one token and play signs. Cancel once and switch mode once; verify microphone activity ends. In a separate run, background the browser and record whether its provider stops capture. V3.0 has no app-level background stop for voice input, so stop capture manually before continuing if the indicator remains on.
- [ ] **Speech out.** With the device connected to a speaker, add only confirmed or manually entered text. Test English, Hindi and Telugu local voices individually and in a mixed message. Verify speech begins only on tapping **Speak draft**. With a required local voice unavailable, verify the text remains available and the user receives status feedback.
- [ ] **Conversation.** Add two items, edit and remove an entry, save a message, clear history, then close and reopen the app. Verify local history is not carried to the new session. Test alternative choices if a result offers them and verify a manual correction is shown before speech.
- [ ] **Camera permission and lifecycle.** In the Sign workspace, confirm nothing starts automatically. Deny camera permission and check the explanation. Then grant it, start a capture and try both a deliberate Stop and switching modes. Test backgrounding, model changes and permission revocation. Watch the browser/OS camera indicator and verify it turns off.
- [ ] **On-device recognition.** Verify the supplied Hello and Sorry local-video cases first. With a consenting fluent signer, try correct examples in daylight, low light, two backgrounds, both camera distances and with a pause before and after each sign. Record correct suggestions, errors, abstentions and timing separately. Include unsupported actions and ordinary hand movements. Confirm no candidate automatically becomes a draft entry or spoken message.
- [ ] **Optional server.** On the private deployment, test denied upload, denied/revoked consent, valid saved Fish, unsupported clip, 15 MB cap, busy response and loss of connectivity. Observe an actual camera replay and record the exact suggestion even when wrong. Verify consent and UI identify server processing and that the service does not retain video bodies.
- [ ] **Optional avatar.** Build locally with avatar flag, test WebGL availability, reduced playback speed and stop/disposal. Do not treat successful animation as linguistic validation.

For reliability evidence beyond device smoke tests, use the separate 30-signer protocol from the V3.0 release. A demonstration with a few clips or one signer cannot establish recognition accuracy.
