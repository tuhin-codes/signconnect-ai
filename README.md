# SignConnect V3.0

SignConnect is an Indian Sign Language communication prototype. Its searchable dictionary contains **103 licensed isolated-sign glosses**. Users can play signs from English, Hindi, or Telugu typed or transcribed input, review recognition suggestions, and assemble an editable message before saving or speaking it.

[Open the public demo](https://signconnect-v3-demo.purpleanchovy4.chatgpt.site/)

## Run locally

Use Node.js 22.12 or later and npm.

```bash
git clone https://github.com/tuhin-codes/signconnect-ai.git
cd signconnect-ai
npm ci
npm start
```

Open <http://127.0.0.1:8080>. The first build prepares the pinned MediaPipe runtime and Hand Landmarker. The browser workflow needs no API credentials.

To enable the optional OpenHands Python inference backend, use Docker and Compose.

```bash
docker compose up --build
```

The first combined startup downloads and verifies the official OpenHands checkpoint. The checkpoint and generated model files stay out of Git. See the [deployment guide](docs/deployment-v30.md) for direct Python setup, HTTPS requirements, and testing.

## Features and limitations

- Search 103 glosses in English, Hindi, and Telugu. The library includes 104 recordings with an alternate Hello example.
- Typed and spoken input plays matched isolated signs in input order. Voice input depends on the browser speech service. Spoken output uses installed local voices.
- On-device and optional server recognition start disabled. Review, correct, or skip each suggestion before adding it to the draft. Speech requires a separate action.
- Recognition can return confident errors, including on replayed camera footage. Continuous ISL translation and validated assistive use remain outside this release.
- The public demo serves the browser frontend. The Python backend passed local integration. Docker startup and physical-device checks remain open. The optional 3D avatar uses inherited animations and is excluded from the public demo.

## Documentation

- [Demonstration guide](docs/demo-v30-final.md)
- [Final audit](docs/final-audit-v30.md)
- [Physical-device checklist](docs/physical-device-checklist-v30.md)
- [Research, accuracy, and dataset provenance](docs/research-v30.md)
- [Recorded-sign and software attribution](public/ATTRIBUTION.md)
- [30-signer validation protocol](docs/collection-protocol-v27.md)
