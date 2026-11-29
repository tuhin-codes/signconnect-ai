# V2.6 evaluation

The four-gloss experimental model was trained on Amrita and additional INCLUDE clips. The candidate and its three rejection gates were frozen before scoring ISL500. All new comparisons project V2.5 onto the same four labels. Legacy predictions outside this scope are counted as abstentions, and former supported glosses outside this scope become unsupported. The original eight-gloss [V2.5 evaluation](evaluation-v25.md) remains available.

| Panel | V2.5 known correct | V2.6 known correct | V2.5 unsupported accepts | V2.6 unsupported accepts | V2.6 known abstentions | V2.6 macro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Amrita legacy | 20/21 (95.2%) | 14/21 (66.7%) | 1/60 (1.7%) | 0/60 (0%) | 7/21 | .650 |
| Amrita expanded | 20/21 (95.2%) | 14/21 (66.7%) | 5/100 (5.0%) | 3/100 (3.0%) | 7/21 | .597 |
| INCLUDE original regression | 8/10 (80.0%) | 7/10 (70.0%) | 11/12 (91.7%) | 0/12 (0%) | 3/10 | .819 |
| INCLUDE V2.5 frozen panel | 6/20 (30.0%) | 12/20 (60.0%) | 13/28 (46.4%) | 1/28 (3.6%) | 8/20 | .712 |
| **ISL500 fresh final** | **25/60 (41.7%)** | **20/60 (33.3%)** | **11/90 (12.2%)** | **4/90 (4.4%)** | **40/60** | **.387** |

On the fresh panel the participant-cluster bootstrap 95% intervals were **25.0–43.3%** for known recognition and **1.1–8.9%** for unsupported false acceptance. Resampling used 2,000 draws over the 15 published user IDs. The estimated false acceptance meets the point target, but the interval does not establish ≤5%. Known recognition misses the 85% target and is lower than V2.5 on this panel. Recognition remains opt-in.

| Fresh ISL500 gloss | V2.5 recall | V2.6 recall |
| --- | ---: | ---: |
| HELLO | 12/15 | 5/15 |
| NIGHT | 0/15 | 0/15 |
| THANKS | 1/15 | 2/15 |
| TODAY | 12/15 | 13/15 |

The [final results JSON](final-evaluation-v26.json) contains per-panel and per-class results, confusion matrices, clip predictions, timing and bootstrap intervals. Macro-F1 averages known labels represented in a panel and penalizes unsupported clips incorrectly mapped to them. The legacy INCLUDE panel has only HELLO and THANKS. The fresh panel includes all four supported glosses, one example of each and six unsupported glosses per participant. No ISL500 material was used in weights, preprocessing choices, calibration, vocabulary selection or thresholds. Dataset identities are independent of fitting, but there is no cross-dataset identity registry proving that every person appears in only one publisher’s archive.

The frozen hash and membership are in [freeze-v26.json](freeze-v26.json) and [isl500-v26-final-manifest.csv](isl500-v26-final-manifest.csv). Acquisition and fold decoders verified 150 unique hashes on that panel, with zero byte matches against the checked development and previous regression manifests.

## Validation, architecture and open-set policy

| Model | Amrita known correct | Amrita unsupported accepts | INCLUDE known correct | INCLUDE unsupported accepts |
| --- | ---: | ---: | ---: | ---: |
| Mixed plain BiLSTM | 9/12 | 0/33 | 7/14 | 1/34 |
| Mixed normalized and augmented | 6/12 | 1/33 | 7/14 | 0/34 |
| Mixed with V2.5 transfer, **selected** | 12/12 | 1/33 | 7/14 | 0/34 |
| Mixed with transfer and hard-negative mining | 12/12 | 1/33 | 7/14 | 0/34 |
| Nearest prototype only | 0/12 | 0/33 | 2/14 | 1/34 |

The selected model retains the skeleton attention BiLSTM. Mixed experiments varied source/class balancing, reference height, mirror and geometric jitter, temporal thinning, and warm start. Hard-negative mining increased weights for training-only unsupported clips with high known-class probability. It tied the selected transfer arm on the two validation panels. The [full validation report](validation-v26.json) includes confidence-only, distance, and distance-plus-energy policies; these gates did not improve the selected arm's validation counts over its confidence-only policy. They remain explicit operations at runtime and were not tuned on ISL500.

The deployed research gate uses temperature **1.3**, minimum score **0.55**, minimum top-two margin **0.40**, source-prototype distance at most **3.0**, and known-energy minimum **1.8874**. Each gate was selected using only the validation rolls/groups and a false-acceptance constraint per source. The temporal live path requires two consistent windows. The [ISLVT diagnostic](diagnostics-v26.json) returned three suggestions over eight sentence files both with and without the extra terminal-window agreement requirement. On [four additional CSLTR sentence clips](csltr-diagnostics-v26.json), neither live rule emitted any suggestion. These are stream-trigger counts, not a false-acceptance rate, because the sentence clips have no aligned per-suggestion gold labels. They do not establish general background-motion rejection.

## Leave one dataset out

The Amrita-only arm fit and calibrated on Amrita, then got **1/20** known and **2/28** unsupported accepts on the prior frozen INCLUDE panel. The INCLUDE-only arm fit and calibrated on INCLUDE, then abstained on all **21 known and 100 unsupported** clips in the expanded Amrita four-gloss regression. Neither arm used the other source's data to choose its thresholds. The mixed model's same-panel results were **12/20 and 1/28**, and **14/21 and 3/100**, respectively. Mixed fitting helped those source-transfer comparisons, but failure on the independent ISL500 source precludes a stable default.
