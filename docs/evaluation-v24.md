# SignConnect 2.4 recognition evaluation

V2.4 restores automatic recognition in a browser camera replay and improves known-sign recall on the inherited clips. It misses both release targets and rejects unseen signs less reliably than V2.3. The eight-sign vocabulary is unchanged.

| Metric | V2.3 inherited regression | V2.4 same clips | V2.4 expanded Amrita holdout |
| --- | ---: | ---: | ---: |
| Correct known signs | 17/45 (37.8%) | 26/45 (57.8%) | 26/45 (57.8%) |
| Known-sign abstentions | 28/45 (62.2%) | 19/45 (42.2%) | 19/45 (42.2%) |
| False accepts on unsupported signs | 1/36 (2.8%) | 14/36 (38.9%) | 26/76 (34.2%) |
| Macro-F1 over the eight known labels, including false positives | 0.457 | 0.622 | 0.572 |

The expanded Amrita holdout adds 40 previously unseen unsupported gloss clips. It falsely accepted 12 of those 40. The historical 45 known and 36 unsupported clips match the V2.3 report. The project targets were 85% known recognition and ≤5% unsupported false acceptance. Every accepted V2.4 suggestion on the 45 known clips was correct in this sample.

| Known gloss | Correct / total | Recall |
| --- | ---: | ---: |
| HELLO | 1/3 | 33.3% |
| NIGHT | 3/6 | 50.0% |
| SORRY | 5/6 | 83.3% |
| STOP | 2/6 | 33.3% |
| STUDY | 3/6 | 50.0% |
| THANKS | 4/6 | 66.7% |
| TODAY | 4/6 | 66.7% |
| WELCOME | 4/6 | 66.7% |

Full ordered confusion matrices and per-class recall values are in [evaluation-v24.json](evaluation-v24.json). Unsupported ground truth uses `BACKGROUND`; rejected predictions use `ABSTAIN`. Macro-F1 is averaged over the known signs. Unsupported clips assigned known labels reduce their precision. The Bash and Python scripts below regenerate the reports.

## Model selection and modality ablation

| Candidate and input | Known correct on calibration | Known macro-F1 | Unsupported accepts |
| --- | ---: | ---: | ---: |
| Pooled logistic, Tasks hands | 14/24 | 0.620 | 1/21 |
| Ordered temporal logistic, Tasks hands | 4/24 | 0.170 | 1/21 |
| Ordered temporal MLP, Tasks hands, with vertical anchor | 17/24 | 0.711 | 1/21 |
| Ordered temporal MLP, Tasks hands, with no vertical anchor | 14/24 | 0.645 | 1/21 |
| RBF SVM over the temporal descriptor, Tasks hands | 12/24 | 0.563 | 1/21 |
| Ordered temporal logistic, Holistic hands | 14/24 | 0.657 | 1/21 |
| Ordered temporal logistic, Holistic hands and pose | 6/24 | 0.333 | 1/21 |
| Ordered temporal logistic, Holistic hands, pose and selected facial landmarks | 9/24 | 0.471 | 1/21 |

Calibration selected a 32-hidden-unit temporal MLP with Tasks hand landmarks and minimal frame-relative height. The extra pose/face coordinates did not improve the tested Holistic linear model. This ablation does not rule out body and face information for larger models or for ISL grammar tasks. The browser ships hand inference only.

Each model fit used the training fold, with deterministic start/end perturbations applied to training examples. The three recording-cohort partitions were disjoint. Within-fold exact duplicates were removed before fitting and scoring. The calibration logits chose a temperature of 1.6 and acceptance thresholds of 0.75 score and 0.32 margin for the selected model. Calibration prioritized at most 5% false acceptance before known-sign performance. The observed validation false acceptance of 1/21 did not hold on either independent evaluation source. No Amrita test or external INCLUDE/ISLVT results contributed to the selected weights or operating point. The reused Amrita cohorts and inferred signer labels limit generalization claims.

## Pretrained comparison

The official AI4Bharat INCLUDE Small Transformer checkpoint loaded successfully and ran on Amrita features. Four of the eight release glosses had exact labels in its 263-class vocabulary (HELLO, NIGHT, THANKS and TODAY). Its original top-1 outputs mapped to no accepted matching glosses on the evaluated clips. The validation-calibrated mapping likewise recognized **0/21** of the held-out clips whose labels overlap the checkpoint and falsely accepted **0/36** legacy unsupported clips. The [pretrained report](pretrained-evaluation.json) contains the full comparison. This measures transfer to Amrita using adapted current MediaPipe preprocessing. It does not estimate the INCLUDE model's accuracy on its own benchmark.

To rerun, install `ml/requirements-pretrained.txt`, check out the linked INCLUDE source revision and obtain the `include_no_cnn_transformer_small.pth` asset from its pinned `pretrained_links.json`. Verify the checkpoint checksum in the dataset notes. Then run:

```bash
OPENBLAS_NUM_THREADS=1 python ml/benchmark_pretrained.py /path/to/amrita/manifest.csv \
  /path/to/INCLUDE /path/to/checkpoint.pth /path/to/include-bench-cache docs/pretrained-evaluation.json --jobs 2
```

## External stress and cross-source checks

- **INCLUDE Greetings:** 2/10 known clips recognized correctly, 8/10 abstained, and 7/12 unsupported clips falsely accepted. Macro-F1 over HELLO and THANKS was 0.143. The signer population and recording conditions can differ from Amrita. Two of the tested glosses map to the release vocabulary. See [evaluation-external-v24.json](evaluation-external-v24.json) for clip-level predictions and confusion.
- **ISLVT sentence stress:** The same streaming rule made ten suggestions across seven of eight sentence recordings. The streams have sentence annotations and no time-aligned labels for the suggested events. These counts characterize over-triggering on continuous material. They are not an unsupported false acceptance rate.
- **Latency:** The offline Amrita test measured 0.69 ms median and 1.25 ms p95 for the Python window feature/classifier computation, excluding video decoding and landmark extraction. Browser timing and its test conditions are recorded in the [engineering release report](release-v24.md).

## Reproduce the frozen benchmark

Use Python 3.12, FFmpeg and a verified copy of the publisher's Amrita v1 archive. Extractor caches and video folders should live outside source control. If a native pool runs out of resources, set `--jobs 1` and rerun against the same cache.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r ml/requirements.txt
npm ci
npm run prebuild
python ml/manifest_v24.py /path/to/amrita.zip docs/amrita-manifest.csv /path/to/amrita
python ml/landmarks_v24.py /path/to/amrita/manifest.csv ml/assets/hand_landmarker.task /path/to/hands --jobs 4
python ml/landmarks_v24.py /path/to/amrita/manifest.csv ml/assets/hand_landmarker.task /path/to/holistic --holistic --jobs 1
OPENBLAS_NUM_THREADS=1 python ml/benchmark_v24.py /path/to/amrita/manifest.csv /path/to/hands \
  --holistic /path/to/holistic --model public/models/isl-v24.json --report docs/evaluation-v24.json
```

To recreate external evaluation, run `ml/acquire_include.py` and `ml/fetch_islvt.py` using the checked-in manifests, then apply `ml/landmarks_v24.py` to each acquired corpus and pass both caches to `ml/evaluate_external.py`. The resolver and commands are documented in [datasets-v24.md](datasets-v24.md).
