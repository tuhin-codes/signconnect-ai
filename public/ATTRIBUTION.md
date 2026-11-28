# Attribution

## ISL examples and model

Amrita SLR – Real Time ISL Dataset, version 1, by Renjith Sasidharan, Manazhy Rashmi, Krishnaraj S Nair, Heera Krishna N S, Karunya Muraleedharan, Nachiketh Gupta Bellamkonda, Suraneni Manideep Rao, Sohit Avvari, Poojari Bhanu Prakash and Davala Tejeswara Rao (2025). [Dataset](https://doi.org/10.17632/dtg9s785v8.1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

SignConnect used a subset of the data to train the included classifier. The eight demonstration videos were resized and re-encoded, and audio and original container metadata were removed. Clip filenames are listed in `ml/export_clips.py`. The bundled recordings and derived model use the same attribution. Inclusion does not imply endorsement by the contributors or institution.

## Third-party code and runtime assets

- Google MediaPipe Hands, Apache License 2.0. The build copies the pinned npm package’s classic JS, WASM, model and graph files for same-origin inference. [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [License](./licenses/MediaPipe-Apache-2.0.txt).
- React and React DOM, MIT. [License](./licenses/React-MIT.txt).
- Three.js, MIT, used in the opt-in avatar preview. [License](./licenses/Three-MIT.txt).
- Vite and scikit-learn are used during development and training, respectively. Dependency versions are recorded in the npm and Python requirements. [Vite](https://github.com/vitejs/vite) · [scikit-learn](https://github.com/scikit-learn/scikit-learn).

## Inherited avatar files

The 15 GLBs were supplied by the project owner in the 2.2 archive. Their embedded track names reference Mixamo. The archive did not include an asset rights manifest or linguistic verification. The default web build serves the attributed video clips and excludes all 15 GLBs. [Adobe Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html).
