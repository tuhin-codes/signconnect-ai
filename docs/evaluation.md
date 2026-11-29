# SignConnect 2.3 model evaluation

## Result

The shipped model learns eight ISL labels and an out-of-vocabulary class from recorded Amrita SLR videos. MediaPipe Hands supplies two-hand landmarks. A temporal logistic-regression classifier processes 12 equally spaced observations with per-feature standardization. It requires agreement across distinct views of the same window, using the original window and small symmetric edge trims. The browser runs the exported coefficients locally.

| Measure | Validation | Held-out recording cohorts |
| --- | ---: | ---: |
| In-vocabulary clips | 24 | 45 |
| Correct across all in-vocabulary clips, counting abstentions as misses | 9/24 (37.5%) | 17/45 (37.8%) |
| In-vocabulary clips with a sign suggestion | 10/24 (41.7%) | 17/45 (37.8%) |
| Correct among those suggestions | 9/10 (90.0%) | 17/17 (100%) |
| Out-of-vocabulary clips that produced a known sign | 0/18 (0%) | 1/36 (2.8%) |
| Landmark coverage before classification, all clips | 36/42 (85.7%) | 77/81 (95.1%) |

Held-out correct by label: HELLO 0/3, NIGHT 4/6, SORRY 4/6, STOP 1/6, STUDY 0/6, THANKS 2/6, TODAY 3/6 and WELCOME 3/6. The 17 correct suggestions are a small subset of the 45 in-vocabulary test clips. The shipped operating point misses most clips in this sample. HELLO and STUDY recognition in particular require more data and evaluation.

An intermediate candidate got 29/45 held-out in-vocabulary clips correct and falsely accepted 5/36 out-of-vocabulary clips. The shipped consensus variant was selected using validation criteria and abstains more often. The initial baseline got 24/45 held-out known clips correct and had no out-of-vocabulary test. Earlier results were inspected during iteration, so the reused test split is exploratory. An independent, untouched external benchmark remains outstanding.

## Data and split

- Downloaded the 1,465,051,081-byte publisher archive for Amrita SLR v1. SHA-256 `663997e687fd0beccfe3102fa93864df1e18ac4109c74b4ee71de601eb135f53` matched the publisher metadata. [Dataset](https://doi.org/10.17632/dtg9s785v8.1).
- Chose eight word folders for the pilot and six other word folders for rejection. The rejection examples are other Amrita signs and do not represent ordinary hand movement or every unseen ISL sign.
- Grouped recordings using explicit names and conservative filename patterns. Representative frames were inspected for consistent appearances. The publisher archive did not provide a verified per-video signer manifest. The split is disjoint by these inferred recording cohorts. Claims about independent signer populations require verified IDs and an external test.
- The training cohorts use the 0403 camera pattern, space-dash pattern, uppercase pattern and the Nachiketh filename prefix. The validation cohort uses the Manideep prefix. The test cohorts use the Krishnaraj prefix and an unprefixed MOV pattern. Several filenames were excluded when they could not be assigned confidently by the selected rules.
- Training used only augmented training rows. Feature configuration and rejection thresholds were chosen by the validation score, taking out-of-vocabulary false accepts into account. The selected feature mode was raw frame-relative coordinates. Score and margin thresholds were 0.80 and 0.25. These scores are not calibrated probabilities of correctness.
- The offline evaluation uses the Python MediaPipe detector on complete video clips. Browser inference uses tracking over live frame windows or deterministic frame reads from a local video. The browser replay check uses a single bundled clip for integration and provides no additional accuracy sample.
- Both tracking and the eight-class model can miss signs in new lighting, distances, camera orientations and signing styles. The evaluator does not measure continuous signing, expressions, ordinary movements, mobile inference latency, random public traffic or sign-language comprehension.

## Reproduce

Download the Amrita SLR v1 archive from its publisher. Keep the data, extracted videos and caches outside the source repository. A Python 3.12 environment and FFmpeg are required.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r ml/requirements.txt
sha256sum /path/to/amrita.zip
python ml/amrita.py /path/to/amrita.zip /path/to/amrita-work
OPENBLAS_NUM_THREADS=1 python ml/train.py /path/to/amrita-work/manifest.csv \
  --dataset 'Amrita SLR v1 (10.17632/dtg9s785v8.1)' \
  --cache /path/to/amrita-cache --jobs 4
python ml/export_clips.py /path/to/amrita-work/manifest.csv public/signs
npm test
```

Use a fresh cache after changing the dataset archive, extractor or manifest. The release contains `docs/model-evaluation.json` with counts and confusion matrices, `docs/model-initial-baseline.json` for comparison, `docs/amrita-manifest.csv` identifying the sampled recordings, and `public/models/isl.json` with the learned weights. Rebuilding the static website uses the exported files and requires neither FFmpeg nor Python.

## Other sources reviewed

| Source | Applicability |
| --- | --- |
| AI4Bharat INCLUDE and OpenHands | Useful comparison and transfer-learning candidates. OpenHands code is Apache 2.0. Confirm the specific weight and training-data terms before distribution. [INCLUDE](https://github.com/AI4Bharat/INCLUDE) · [OpenHands](https://github.com/AI4Bharat/OpenHands) |
| ISL-CSLTR | Publisher lists CC BY 4.0 and sentence-level video annotations. Candidate for training and benchmarking continuous sentences. [Dataset](https://doi.org/10.17632/kcmpdxky7p.1) |
| Emergency words | Publisher lists CC BY 4.0 and eight isolated words. A candidate for a separate domain test. The file listing did not expose an archive via the tested endpoint. [Dataset](https://doi.org/10.17632/2vfdm42337.1) |
| ISLTranslate and CISLR | Useful research references. CISLR is CC BY-NC, which matters for a startup deployment. [Project](https://github.com/Exploration-Lab/ISLTranslate) |
| FDMSE-ISL | Large academic/non-commercial corpus with access approval. [Access terms](https://cs.rkmvu.ac.in/~isl/isl-dataset/) |
