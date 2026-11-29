"""Create an auditable manifest from the Amrita SLR v1 publisher archive."""
import argparse
import csv
import re
import zipfile
from pathlib import Path, PurePosixPath

GROUPS = {
    "38.thankyou": "THANKS", "9.hello": "HELLO", "32.sorry": "SORRY",
    "34.stop": "STOP", "36.study": "STUDY", "39.today": "TODAY",
    "41.welcome": "WELCOME", "27.Night": "NIGHT",
    "30.sleep": "BACKGROUND", "33.stand": "BACKGROUND",
    "31.sit": "BACKGROUND", "42.work": "BACKGROUND",
    "44.teeth": "BACKGROUND", "45.hand": "BACKGROUND",
}


def build_manifest(archive, root):
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    with zipfile.ZipFile(archive) as source:
        for entry in sorted(source.namelist()):
            original = PurePosixPath(entry)
            label = GROUPS.get(original.parent.name)
            name = original.stem
            if not label or original.suffix.lower() not in {".mp4", ".mov"}:
                continue
            # Named cohorts and camera-specific filename patterns. Ambiguous
            # spellings are excluded. See docs/evaluation.md for scope.
            if (match := re.match(r"(krishnaraj|manideep|nachiketh)", name, re.I)):
                signer = match[1].lower()
            elif re.fullmatch(r"0403\(\d+\)", name):
                signer = "camera-0403"
            elif re.fullmatch(r"[A-Za-z ]+ -[1-3]", name):
                signer = "space-dash"
            elif re.fullmatch(r"[A-Za-z ]+[1-3]", name) and original.suffix.lower() == ".mov":
                signer = "mov"
            elif re.fullmatch(r"[A-Z ]+ [1-3]", name):
                signer = "uppercase"
            else:
                continue
            split = ("test" if signer in {"krishnaraj", "mov"} else
                     "validation" if signer == "manideep" else "train")
            destination = root / original.parent.name / original.name
            destination.parent.mkdir(exist_ok=True)
            destination.write_bytes(source.read(entry))
            rows.append((destination.relative_to(root), label, signer, split))
    with (root / "manifest.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(("file", "label", "signer", "split"))
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    build_manifest(args.archive, args.root)
