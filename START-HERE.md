# SignConnect V3.0

SignConnect is an ISL communication prototype with **103 searchable recorded glosses**, English, Hindi and Telugu text and voice workflows, and a message builder. Speech depends on browser speech input support and installed local voices. Recognition requires opt-in and every suggested sign must be reviewed.

## Start the included build

Extract the ZIP, open its top-level folder in a terminal, and run this command with Node.js installed:

```sh
node start.mjs
```

Open <http://127.0.0.1:8080>. Try the Sign dictionary first. Start the full prototype with its optional pretrained backend from `source/` using `docker compose up --build`. The first full launch downloads the official checksum-pinned checkpoint. See the [deployment guide](docs/deployment-v30.md).

## Explore the prototype

- [Demonstration with real included recordings](docs/demo-v30.md)
- [Pretrained model comparison, dictionary provenance and licensing](docs/research-v30.md)
- [Verification and limitations](docs/release-v30.md)
- [30-signer independent evaluation protocol](docs/collection-protocol-v27.md)

Playback shows isolated signs in the order entered. Sentence-level ISL translation remains a research task. Recognition can be confidently wrong and starts disabled. Suggestions can only reach the message draft after confirmation. Speech requires a separate click.

## Restore Git history

From the extracted release folder:

```sh
git clone -b signconnect-v3.0 SignConnect-history.bundle SignConnect
```

The bundle preserves the V2.2 import, all release tags through `v3.0.0`, and their commits. For an offline model-asset preparation step, copy `source/ml/assets/hand_landmarker.task` to the same path in the cloned project. The extracted `source/` already contains it.
