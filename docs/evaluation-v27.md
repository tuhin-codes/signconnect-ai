# V2.7 recognition and product verification

V2.7 expands recorded playback to 50 localized glosses and adds an opt-in, 263-class OpenHands backend. No experimental engine was promoted as reliable. Measuring support from the two experiments separately matters: the on-device benchmark defines four known glosses, while the OpenHands table uses the entire published checkpoint inventory. Results across those denominators are not direct head-to-head comparisons.

## Four-gloss experiments

| ISL500 regression, 15 published participant groups | Known correct | Unsupported accepted | Known abstained | Macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| V2.6 browser | 20/60 (33.3%) | 4/90 (4.4%) | 40/60 | .387 |
| Frozen shared head | 19/60 (31.7%) | 3/90 (3.3%) | 41/60 | .374 |
| Frozen variant head selected by validation | 19/60 (31.7%) | 3/90 (3.3%) | 41/60 | .374 |
| Fine-tuned variant head | 13/60 (21.7%) | 1/90 (1.1%) | 47/60 | .263 |
| Supervised contrastive variant head | 17/60 (28.3%) | 2/90 (2.2%) | 43/60 | .331 |
| Frozen video MC3-18 plus linear probe | 0/60 | 0/90 | 60/60 | .000 |
| V2.6 landmarks plus MC3-18 fusion | 9/60 (15.0%) | 2/90 (2.2%) | 51/60 | .231 |

On the expanded Amrita regression, the selected variant head reached 15/21 known correct and 4/100 unsupported accepts. On the frozen INCLUDE regression it reached 12/20 and 1/28. The V2.6 browser baseline reached 14/21 and 3/100 on Amrita and 12/20 and 1/28 on INCLUDE. The four bridged labels were held fixed before access to fresh Bridge clips. Final evaluation preserved old benchmark roles. We retained the V2.6 and V2.5 browser engines and did not put any of the new four-gloss weights in the normal inference path.

| Four-gloss ISL500 recall | V2.6 | Frozen variants | Contrastive variants |
| --- | ---: | ---: | ---: |
| Hello | 5/15 | 4/15 | 3/15 |
| Night | 0/15 | 0/15 | 0/15 |
| Thank you | 2/15 | 2/15 | 1/15 |
| Today | 13/15 | 13/15 | 13/15 |

The selected variant arm's participant bootstrap interval was 21.7–41.7% for known correctness and 0–6.7% for unsupported false acceptance, using 2,000 resamples. The inherited model's corresponding intervals were 25.0–43.3% and 1.1–8.9%. No variant transfer was established for NIGHT. The Amrita-only holistic ablation yielded 11/21 known and 4/100 unsupported accepts for hands, 4/21 and 0/100 with pose added, and 9/21 and 6/100 with face added. This tests one feature recipe and corpus and does not exclude useful pose or nonmanual information.

## Fresh dataset check

The locked Bridge selection consists of one HELLO, one NIGHT and 36 unsupported exact glosses. There is no verified participant/session metadata and the two positives look like the same performer. The other two supported pilot classes were absent under the predeclared lookup within the public partial conversion. All 38 exact hashes are unique and disjoint from the checked Amrita/INCLUDE development and INCLUDE/ISL500 regression manifests. The panels cover different publishers; distinct-person independence is unverified across publishers.

The inherited V2.6 model recognized **1/2** and accepted **2/36** unsupported clips. The selected variant head recognized **0/2** with **2/36** unsupported accepts. The tuned arm recognized **0/2** and accepted **0/36**. With only two positives, even 1/2 gives a clip-level Wilson interval of about 9.5–90.5%; 2/36 is about 1.5–18.1%. These descriptive intervals do not adjust for shared signers or recordings. The Bridge data was not used to train, tune or select any evaluated model.

## Official OpenHands checkpoint

The pinned prototype operates at minimum score .85 and margin .25, chosen as fixed demonstrator settings before the external benchmark. These numbers are heuristic, not probability calibration or a release gate. The adapter uses 20 fps and MediaPipe Holistic complexity 1 from the bundled Python wheel. The checkpoint uses hands and selected pose landmarks. The frontend sends 2.8-second video windows only after opt-in and pauses automatic submissions while a suggestion awaits review.

| Independent or diagnostic panel | Known correct | Unsupported accepted | Known abstained | Macro-F1 | CPU median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Playback diagnostics | 2/19 | 2/4 | 2/19 | .111 | 2.62 / 3.70 s |
| ISL500 regression sample, 3 participants | 0/24 | 4/6 | 6/24 | .000 | 8.08 / 13.87 s |
| Fresh Bridge exact-gloss panel | 0/2 | 29/36 (80.6%) | 1/2 | .000 | 2.93 / 5.13 s |

Offline latency includes FFmpeg, landmark extraction and inference on the shared CPU, with concurrent workloads. It excludes upload. Playback diagnostics are not independent and include a known-source INCLUDE clip. Given the local adapter and external results, these numbers do not evaluate every official OpenHands implementation/checkpoint or imply the upstream papers measured the same task.

## Operating characteristics and checks

[Operating curve](operating-curve-v27.png) · [CSV](operating-curve-v27.csv). The curve sweeps confidence only on the historical ISL500 panel, holding the other gates fixed. Dots locate the frozen thresholds. This analysis does not choose between candidates using the test panel. The earlier local streaming rules use agreement across two windows; prior real sentence-stream diagnostics remain available in [V2.6 results](evaluation-v26.md). The video/landmark hybrid suppresses more false accepts while losing too much recall and was not deployed.

The two retained browser experimental model payloads are under 0.5 MB each. The OpenHands extracted tensors are about 6.3 MiB. The frozen video encoder is about 44.7 MB plus the exported head, and is not served in the browser. The JSON includes per-model post-feature classification timing. Browser integration measured tracker and classifier timing separately and reports the JavaScript heap sample, which excludes the decoder and WASM/GPU memory.

[Complete metrics](evaluation-v27.json) include per-class recall, predictions, confusion matrices, matching vocabulary, consumed-panel metadata, and intervals. [OpenHands Bridge](openhands-bridge-v27.json), [OpenHands ISL500](openhands-isl500-v27.json) and [OpenHands playback](openhands-playback-v27.json) preserve original proposed classes and thresholded scores. [Validation results](validation-v27.json) and [checkpoint/manifest hashes](freeze-v27.json) document the selection.

The Chromium server test correctly recognized a saved Fish clip and exercised Hindi/Telugu labeling and user-triggered speech. The automatic server camera replay emitted Brown for a Fish recording, a confirmed error. The on-device tests retained correct replay examples for the existing experiments and tested local files and unsupported clips. Recognition remains disabled by default. Tests did not use a physical camera, smartphone or microphone, and did not hear a physical speaker.

## Reproduce

Install the requirements from `ml/requirements-v25.txt`, `ml/requirements-video-v25.txt` in separate environments as needed, add matplotlib for charts, and use the acquired sources/checkpoints in the prior releases. Reuse the pinned asset file at `ml/assets/hand_landmarker.task`. Unless specified, execute from the source root.

1. Recreate Amrita and INCLUDE folds and feature caches via the acquisition and landmark commands in [V2.6 notes](evaluation-v26.md) and [V2.5 notes](evaluation-v25.md).
2. Run `python ml/train_v27.py docs/development-v26.csv AMRITA_CACHE INCLUDE_CACHE public/models/isl-v26-research.json OUT`. The script reads training and validation exclusively.
3. For Bridge, save the publisher's [Parquet index](https://datasets-server.huggingface.co/parquet?dataset=bridgeconn%2Fsign-dictionary-isl) as JSON, and run `python ml/acquire_bridge_v27.py select BRIDGE_DIR INDEX.json` with PyArrow. Verify selection against `docs/bridge-v27-locked-selection.json`, then run the same command with `acquire`. The script uses local sparse Arrow files; allow over 1 GiB of actual disk space. Verify the published manifest and run `python ml/landmarks_v24.py BRIDGE_DIR/manifest.csv ml/assets/hand_landmarker.task BRIDGE_CACHE`.
4. Run `ml/video_transfer_v25.py` on the Amrita, INCLUDE and ISL500 manifests with the pre-verified Kinetics checkpoint to build the frozen features. Use train/validation/test folds appropriate to each panel. Run `python ml/evaluate_v27.py --help` for the ordered input paths and supply the five source panels and frozen variant weights. Run `python ml/plot_v27.py docs/operating-curve-v27.csv docs/evaluation-v27.json docs/operating-curve-v27.png` to recreate the chart.
5. Follow [deployment](deployment-v27.md) to install the OpenHands checkpoint. Run `PYTHONPATH=. python ml/benchmark_openhands_v27.py server/models REPORT.json --manifest PANEL.csv --media MEDIA_DIR` for each recorded panel. Manifests are under `docs/`.

The engineering targets remain 85% correct known signs, at most 5% unsupported false acceptance, and reliable automatic camera inference. No tested system met them together. More modeling against the same clips would not resolve signer coverage or linguistic equivalence. The [collection protocol](collection-protocol-v27.md) describes the independent consented recordings needed to establish reliability.
