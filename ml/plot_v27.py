"""Plot known recognition and abstention as functions of unsupported false acceptance."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def plot(table, report, output):
    with table.open(newline='') as file:
        rows = list(csv.DictReader(file))
    baseline = json.loads(report.read_text())['panels']['isl500-v26-final-manifest']
    names = {
        'v26-browser-model': 'V2.6 on-device', 'frozen-variants': 'Frozen variant head',
        'tuned-variants': 'Fine-tuned variant head', 'contrastive-variants': 'Contrastive variant head',
        'mc3-frozen': 'Frozen MC3-18', 'v26-mc3-fusion': 'V2.6 + MC3-18',
    }
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.1), layout='constrained')
    for method, name in names.items():
        selected = [r for r in rows if r['method'] == method]
        far = np.array([int(r['false_accepts']) / int(r['unsupported_total']) for r in selected]) * 100
        for ax, key, frozen_key in zip(axes, ('known_correct', 'known_abstained'), ('known_correct', 'known_abstained')):
            y = [int(row[key]) / int(row['known_total']) * 100 for row in selected]
            line, = ax.plot(far, y, label=name, linewidth=1.6, alpha=.9)
            record = baseline[method]
            ax.scatter([record['unsupported_false_accepts'] / record['unsupported_total'] * 100],
                       [record[frozen_key] / record['known_total'] * 100], color=line.get_color(), s=25, zorder=5)
    for ax, title in zip(axes, ('Correct known signs (%)', 'Known signs abstained (%)')):
        ax.set(xlabel='Unsupported signs falsely accepted (%)', ylabel=title, ylim=(-2, 103), xlim=(-.2, None))
        ax.axvline(5, linestyle='--', color='#374151', linewidth=1)
        ax.grid(alpha=.2)
    axes[0].axhline(85, linestyle='--', color='#374151', linewidth=1)
    axes[0].legend(loc='upper right', fontsize=8)
    fig.suptitle('ISL500 regression panel · 60 known clips, 90 unsupported clips')
    fig.savefig(output, dpi=170)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('table', 'report', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    plot(args.table, args.report, args.output)
