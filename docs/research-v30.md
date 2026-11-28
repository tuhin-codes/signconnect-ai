# Model and dictionary research

## Continuous translation candidates

| Candidate | Evidence and decision |
| --- | --- |
| [iSign](https://exploration-lab.github.io/iSign/) | The official benchmark covers continuous ISL video-to-English, pose-to-English and generation. The [dataset card](https://huggingface.co/datasets/Exploration-Lab/iSign) lists CC BY-NC-SA 4.0 for the research dataset. Its English sentence benchmarks do not establish reliability for live camera Indian Sign Language or for direct Hindi and Telugu output. |
| [iSign T5 pose-to-text](https://huggingface.co/manavdhamecha77/iSign-t5-pose-to-text/tree/80e60781f37f5c2720a7bc927398fdd9b0c32298) | A real community release provides T5-small, base and large checkpoints, each requiring the pose encoder and documented preprocessing. The model card directs downstream use to iSign’s terms. Git/Hugging Face metadata supplies no separate model license. No independent application benchmark or suitably licensed deployment basis was established, so the checkpoint and code were not incorporated. |
| [ISLTranslate](https://github.com/Exploration-Lab/ISLTranslate) | The paper describes a transformer trained on ISL-English video-sentence pairs and publishes benchmark results. The repository’s GitHub releases endpoint returned no releases and the Hugging Face model search returned no results for the exact project name. This did not establish a verified deployment checkpoint or permission chain. |
| [Qwen2.5-VL](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct) | The Apache-2.0 3B model supports video input. The inspected card does not establish validated continuous ISL translation. General visual interpretation is insufficient to verify signer-specific grammatical or lexical distinctions. No generic model’s outputs were presented as ISL translation. |
| [VideoMAE](https://github.com/MCG-NJU/VideoMAE) | A pretrained video representation family with generic tasks. Turning it into an ISL translation system requires paired data, supervised evaluation and a text decoder. The V2.7 frozen MC3 experiments are the existing generic video benchmark. See [V2.7 results](evaluation-v27.md). |
| [OpenHands](https://openhands.ai4bharat.org/en/latest/instructions/models.html) | The publisher provides isolated sign classifiers including BiLSTM and BERT. Both were executed on real ISL recordings. Neither establishes continuous translation. |

## Additional OpenHands checkpoint

The official `include_bert.zip` release was retrieved and SHA-256 verified. The deterministic adapter uses the inherited 27 landmarks, selected pose/hand features, a fixed 120-frame input, and the same .85 score/.25 margin thresholds as the released BiLSTM. The experiment disables an unconditional dropout in the upstream inference code and describes its results as an adapter comparison, not a reproduction of published test accuracy. No threshold was tuned on either panel.

| Model and panel | Correct known | Known abstained | Unsupported accepts | Macro-F1 | CPU p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BiLSTM, Bridge regression | 0/2 | 1/2 | 29/36 | .000 | 2.93 / 5.13 s |
| BERT, Bridge regression | 1/2 | 1/2 | 9/36 | .333 | 2.50 / 4.34 s |
| BiLSTM, playback diagnostics | 2/19 | 2/19 | 2/4 | .111 | 2.62 / 3.70 s |
| BERT, playback diagnostics | 0/19 | 13/19 | 2/4 | .000 | 2.29 / 3.86 s |

Bridge was sampled in V2.7 and remains a regression. It has only two exact-gloss positives and no verified signer identities. BERT recognized the Bridge NIGHT sample and abstained on HELLO. It still accepted **25%** of unsupported items. Playback diagnostics include an INCLUDE clip and are not independent of the training distribution. Latency includes decoding and landmarks; these are separate measurements, not a controlled CPU microbenchmark. A strict two-model consensus rejected **all known clips** in both panels. It accepted no unsupported clips and was not deployed. The V3.0 optional runtime keeps the already integrated BiLSTM because the new checkpoint did not demonstrate a reliable performance improvement. Recognition is disabled initially.

Machine-readable [BERT Bridge](bert-bridge-v30.json), [BERT playback](bert-playback-v30.json), [Bridge consensus](consensus-bridge-v30.json), and [playback consensus](consensus-playback-v30.json) include per-class counts, predictions, confusion matrices and latency. Existing V2.6 and V2.7 reports remain unchanged. V3.0 does not supply a fresh signer-independent accuracy claim.

To reproduce, install the backend and the existing research Transformers dependencies. Download the official `include_bert.zip` into an archive directory from the [upstream release](https://github.com/AI4Bharat/OpenHands/releases/tag/checkpoints_v1). The script validates the pinned digest. Run:

```sh
PYTHONPATH=. python ml/benchmark_bert_v30.py server/models BERT.json \
  --archives CHECKPOINT_ZIPS --manifest docs/bridge-v27-final-manifest.csv --media BRIDGE_VIDEO_ROOT
PYTHONPATH=. python ml/compare_openhands_v30.py docs/openhands-bridge-v27.json BERT.json CONSENSUS.json
```

The same commands accept `docs/openhands-playback-selection-v27.csv` with `public/signs` and the matching playback BiLSTM report. Raw Bridge recordings and third-party checkpoints remain outside the package.

## Dictionary choice and provenance

The local dictionary combines 44 Amrita clips and 59 INCLUDE glosses, plus one alternate INCLUDE recording for Hello. The new selection uses the [INCLUDE Zenodo release](https://zenodo.org/records/4010759), published CC BY 4.0. Each new clip was fetched with ZIP byte ranges, checked against member CRC and length, re-encoded as silent H.264 MP4 and checked for duration and codec. Recorded labels are publisher glosses. The catalog does not assert dialect equivalence, and local display aliases do not create additional ISL recordings.

Sources checked for broader search include the [ISLRTC dictionary](https://data.gov.in/catalog/indian-sign-language-dictionary) and the [Bridge Sign Dictionary](https://huggingface.co/datasets/bridgeconn/sign-dictionary-isl). The ISLRTC catalog is a valuable reference, but access to catalogue records alone does not establish the right to bundle every associated video. Bridge’s CC BY-SA corpus remains an external assessment source. Using INCLUDE’s redistributable assets makes the user-facing dictionary independent of a third-party API, authentication and video hosting availability.

V3.0’s enacted selection is in `ml/library-v30.tsv`. Reacquire with `python ml/acquire_library_v30.py ml/library-v30.tsv RAW_CACHE public/signs src/sign/library-v30.json`. The published clip and transcoded hashes are keyed by ID in the generated catalog. An ffmpeg version change can affect the transcoded hash. See [earlier provenance](sources-v27.md) and the preserved [30-signer collection protocol](collection-protocol-v27.md).
