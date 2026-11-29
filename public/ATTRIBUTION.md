# Attribution

## ISL examples and model

Amrita SLR – Real Time ISL Dataset, version 1, by Renjith Sasidharan, Manazhy Rashmi, Krishnaraj S Nair, Heera Krishna N S, Karunya Muraleedharan, Nachiketh Gupta Bellamkonda, Suraneni Manideep Rao, Sohit Avvari, Poojari Bhanu Prakash and Davala Tejeswara Rao (2025). [Dataset](https://doi.org/10.17632/dtg9s785v8.1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

SignConnect used a subset of the data to train the included classifier. The 44 Amrita playback videos were resized and re-encoded, and audio and original container metadata were removed. The original eight clip filenames are listed in `ml/export_clips.py`. The 36 new Amrita recordings are identified by exact member name and hash in `docs/playback-provenance-v27.json` in the source archive. The bundled recordings and derived model use the same attribution. Inclusion does not imply endorsement by the contributors or institution.

### INCLUDE recordings

Sridhar et al. (2020), INCLUDE, AI4Bharat. [Dataset record](https://zenodo.org/records/4010759) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). SignConnect resized and re-encoded 59 INCLUDE glosses and an alternate Hello example, discarding audio and original container metadata. V3.0’s 53 additional examples are listed by archive member and original and encoded hashes in `src/sign/library-v30.json`. Exact member names and hashes appear in `docs/playback-provenance-v27.json` in the source archive.

The playback labels follow the publishers' glosses. These recordings illustrate isolated signs.

## Third-party code and runtime assets

- Google MediaPipe Tasks Vision, Apache License 2.0. The build serves the pinned WASM runtime and versioned Hand Landmarker model from the same origin. [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [License](./licenses/MediaPipe-Apache-2.0.txt).
- React and React DOM, MIT. [License](./licenses/React-MIT.txt).
- Three.js, MIT, used in the opt-in avatar preview. [License](./licenses/Three-MIT.txt).
- Vite and scikit-learn are used during development and training, respectively. Dependency versions are recorded in the npm and Python requirements. [Vite](https://github.com/vitejs/vite) · [scikit-learn](https://github.com/scikit-learn/scikit-learn).

## Inherited avatar files

The 15 GLBs were supplied by the project owner in the 2.2 archive. Their embedded track names reference Mixamo. The archive did not include an asset rights manifest or linguistic verification. The default web build serves the attributed video clips and excludes all 15 GLBs. [Adobe Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html).
