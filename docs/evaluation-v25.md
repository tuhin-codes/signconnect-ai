# SignConnect 2.5 evaluation

The candidate clears the known-sign target on the inherited Amrita comparison. It misses the false-acceptance target there and misses both targets on the new cross-source panel. The release includes the BiLSTM as an opt-in experiment.

| Panel | Known correct | Known abstained | Unsupported falsely accepted | Known macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| V2.4 Amrita legacy | 26/45 (57.8%) | 19/45 | 14/36 (38.9%) | 0.622 |
| V2.5 Amrita legacy | 42/45 (93.3%) | 3/45 | 9/36 (25.0%) | 0.899 |
| V2.5 Amrita expanded | 42/45 (93.3%) | 3/45 | 21/76 (27.6%) | 0.816 |
| V2.4 INCLUDE legacy | 2/10 (20.0%) | 8/10 | 7/12 (58.3%) | 0.143 |
| V2.5 INCLUDE legacy | 8/10 (80.0%) | 2/10 | 11/12 (91.7%) | 0.644 |
| V2.4 **fresh INCLUDE** | 2/20 (10.0%) | 18/20 | 10/28 (35.7%) | 0.059 |
| V2.5 **fresh INCLUDE** | 6/20 (30.0%) | 14/20 | 14/28 (50.0%) | 0.234 |
| V2.5 stricter rejection, fresh INCLUDE | 3/20 (15.0%) | 17/20 | 8/28 (28.6%) | 0.094 |

The stricter arm accepted 3/36 unsupported signs and recognized 14/45 known signs on legacy Amrita. Its rejection rule was optimized on calibration only, where it accepted 0/21 unsupported signs and recognized 6/24 known signs. It remains an offline research arm. The selected model's remaining known clips abstained in both the legacy and fresh panels.

| Class | V2.5 Amrita legacy recall | V2.5 fresh INCLUDE recall |
| --- | ---: | ---: |
| HELLO | 3/3 | 4/5 |
| NIGHT | 6/6 | 0/5 |
| SORRY | 6/6 | — |
| STOP | 4/6 | — |
| STUDY | 6/6 | — |
| THANKS | 6/6 | 2/5 |
| TODAY | 5/6 | 0/5 |
| WELCOME | 6/6 | — |

An em dash means the class had no samples in the fresh panel. With six and fourteen events, the approximate Wilson 95% intervals are 14.5–51.9% for 6/20 correct and 32.6–67.4% for 14/28 false acceptance. Clip correlations and unknown signer overlap make these descriptive intervals only.

[Final evaluation JSON](final-evaluation-v25.json) has exact per-class recalls, confusion matrices, clip-level results, subgroup counts and unsupported abstention. Macro-F1 averages known classes with at least one ground-truth sample in that panel. Known suggestions on unsupported inputs count against precision. Unsupported rejection is represented by `ABSTAIN`. On the eight inherited ISLVT sentences, the streaming policy made 16 suggestions across seven clips. That is a continuous-stream stress indicator, because those clips lack labels aligned to each emitted suggestion.

## Calibration-only architecture comparison

| Candidate | Known correct | Unsupported false accepts | Known macro-F1 |
| --- | ---: | ---: | ---: |
| Pooled skeleton logistic | 14/24 | 1/21 | 0.620 |
| Temporal skeleton MLP | 9/24 | 1/21 | 0.475 |
| LSTM | 20/24 | 1/21 | 0.871 |
| BiLSTM with attention | 23/24 | 1/21 | 0.939 |
| BiLSTM with distance support | 22/24 | 1/21 | See JSON |
| TCN | 13/24 | 0/21 | 0.575 |
| Lightweight Transformer | 22/24 | 3/21 | 0.884 |
| Lightweight Transformer with distance support | 5/24 | 0/21 | See JSON |
| Kinetics MC3-18 frozen video features with a linear head | 5/24 | 0/21 | See JSON |

The full [skeleton calibration report](calibration-v25.json) includes mirror variants, all distance-gating variants and operating points. The Transformer without distance gating could not reach the calibration false acceptance ceiling on the declared score/margin grid. The pretrained MC3-18 transfer probe recognized 5/45 Amrita test clips and falsely accepted 13/76 unsupported clips. Its macro-F1 was 0.111, with 39/45 known abstentions. This lightweight frozen-feature probe used eight 80×80 letterboxed RGB frames, a 512-value embedding and a linear head, so it does not establish a ceiling for full video fine-tuning. The separate AI4Bharat INCLUDE pretrained comparison remained as documented in [V2.4](evaluation-v24.md). No evaluation results from the new INCLUDE panel were used to choose the research model, weights, thresholds or split.

The browser candidate used validation temperature 0.65, minimum score 0.55 and minimum margin 0.35. The [freeze record](freeze-v25.json) contains SHA-256 fingerprints of both research arms and the fresh test manifest. The new panel has 20 known clips from four labels and 28 unsupported clips from seven other labels. The raw membership was deterministically fixed, excluding the 22 prior INCLUDE members. No INCLUDE footage went into training or calibration.

## Reproduce

Use Python 3.12 and the pinned versions in `ml/requirements-v25.txt`; the video probe additionally uses `ml/requirements-video-v25.txt`. Recreate Amrita and its hand-landmark cache with the [V2.4 extraction commands](evaluation-v24.md). For the development fit and model selection:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python ml/reliability_v25.py train \
  /data/amrita/manifest.csv /data/hands-cache --output /data/models-v25
```

`ml/freeze_v25.py` regenerates the lock and calibrates the zero-validation-false-acceptance secondary arm. `ml/acquire_final_v25.py` recreates the clip list and verifies ZIP CRCs and disjoint hashes. Use `ml/landmarks_v24.py` on the new manifest to make camera-equivalent cached landmarks. Run `python ml/evaluate_v25_release.py --help` for the paths to the four frozen manifests and caches. The evaluator checks the model and fresh-test hashes before scoring. Training and final evaluation are deliberately separate.

To rerun the frozen-video comparison, obtain the pinned MC3-18 checkpoint in [datasets-v25.md](datasets-v25.md). Run `ml/video_transfer_v25.py` over train/validation, then run `ml/reliability_v25.py train --only video-transfer ... --video /path/to/mc3-cache`. Extract held-out RGB embeddings separately with `--splits test` and use `ml/reliability_v25.py evaluate` with the frozen transfer head.

See [research findings](research-v25.md) and [browser verification](release-v25.md) for the pipeline audit, model size, runtime and limits.
