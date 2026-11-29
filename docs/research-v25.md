# SignConnect 2.5 research findings

## Domain and data audit

The V2.4 performance gap coincides with a large shift in what the tracker sees. The values below are medians across clips in the inherited panels. Hand coverage means the fraction of sampled frames in a clip with at least one reported hand. Palm scale is measured relative to frame height.

| Signal | Amrita known | INCLUDE known regression | Amrita unsupported | INCLUDE unsupported regression |
| --- | ---: | ---: | ---: | ---: |
| Frame rate | 30 | 25 | 30 | 25 |
| Hand coverage | 51.7% | 95.2% | 57.6% | 100.0% |
| Both hands detected | 16.7% | 64.1% | 4.3% | 66.0% |
| Palm scale | 0.095 | 0.055 | 0.090 | 0.050 |
| Clip duration | 2.23 s | 2.16 s | 2.33 s | 2.20 s |

Palm normalization reduces camera-scale differences. It cannot recover undetected joints or erase presence patterns. Hand-visibility and hand-count differences give the classifier an opportunity to learn a corpus shortcut. These measurements establish the shift. They do not prove the network relied on a particular shortcut. The difference in hand coverage also indicates that missing landmarks alone cannot explain INCLUDE errors. Frame-rate differences are partly controlled by the 12 Hz sampler. Camera setup and signer demographics are incompletely described at clip level.

- The eight vocabulary entries were maintained. Publisher folder labels are used as ground truth. HELLO, THANKS, TODAY and NIGHT have lexical matches in the new INCLUDE panel. Close labels such as *Good night* and *Good morning* remain unsupported per the predefined mapping. A Deaf signer did not review linguistic equivalence or variants. Shared English glosses can cover different signing variants.
- The V2.4 manifest already removed 22 exact repeat rows. The V2.5 audit checked the remaining Amrita and inherited external sources. The folds have zero exact cross-fold Amrita copies, and the inherited INCLUDE files have zero exact copies in Amrita. The frozen INCLUDE acquisition rejects exact hashes repeated from its earlier panel or within its new sample.
- Amrita splits use disjoint **inferred recording groups**. These are proxies based on filenames. Verified signer identities are unavailable. Independent INCLUDE data verifies a source shift for four signs. Neither that fact nor an absence of exact duplicates proves person-level independence.
- The [duplicate diagnostic](duplicate-audit-v25.json) uses three grayscale frame samples per clip, DCT hashes and an 8/189 Hamming-distance cutoff. The screen flagged 22 pairs, all between the two INCLUDE panels. Four same-gloss pairs were spot-checked at three sampled points. The pairs showed matching outfits and backgrounds with differences in hand position or timing, consistent with repeated takes from shared recording sessions. These are fresh clips from a separate training source; the two INCLUDE panels are not signer-disjoint. Neither INCLUDE panel was used to fit or calibrate the model. No Amrita-to-fresh-INCLUDE pair was flagged and no byte-identical media crossed those sources. The screen cannot rule out other similar recordings or shared signers. [Domain audit data](audit-v25.json) records the aggregate measurements.

## Candidate designs

All trainable skeleton heads fit 166 deduplicated Amrita training clips, using small temporal window perturbations. The 45 calibration clips were separate. Ordered skeleton descriptors project two hands onto 10 normalized time steps. They represent detection, wrist translation and wrist-relative selected joints. Browser and Python both use the pinned Hand Landmarker VIDEO model and the same descriptor. A PyTorch-to-browser probability test checks the shipped BiLSTM.

The comparison included pooled logistic regression, an ordered-window MLP, LSTM, BiLSTM with attention, TCN, a two-block lightweight Transformer, and an offline transfer head over frozen MC3-18 video features. Additional mirrored training arms tested orientation sensitivity for the pooled and MLP baselines. Kinetics-pretrained MC3-18 was evaluated on the same Amrita partitions without fitting the encoder.

Unknown-sign training used explicit unrelated ISL word clips in a `BACKGROUND` class. Each known class had a fitted distance profile from original training features. The experimental open-set alternative combined softmax temperature, top-two score margin, and a standardized feature-distance radius. An operating point at zero calibration false accepts was frozen as a secondary arm before scoring. It rejected more known clips and still failed the independent false-acceptance target.

The audit found 136 before/after intervals in training where neither hand was detected. These were inspected to characterize idle inputs and were not labeled as arbitrary human gestures. The browser requires real hand evidence and rejects empty and undersampled windows. The ISLVT sentence replay checks temporal over-triggering. A curated corpus of non-sign movements, hand-only idle gestures and real conversational webcam inputs remains unavailable. None of the resulting stress counts is presented as isolated-sign accuracy.

## Architecture decision

The attention BiLSTM led the included skeleton calibration experiments at 23/24 known clips with 1/21 false accepts, and is compact enough to run directly in the browser. The production JavaScript executes the exported recurrent gates and attention. No hosted inference is needed. The selected weights and thresholds were frozen before opening the new INCLUDE results. Recognition is disabled by default and is available as an explicit experiment. There is no model that cleared both release thresholds.

The full results are in [evaluation-v25.md](evaluation-v25.md), including the held-out calibration, stricter rejection, pretrained and cross-source comparisons.
