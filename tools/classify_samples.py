#!/usr/bin/env python3
"""Classify MPC-SD drum loops / percussion one-shots with PANNs CNN14 (AudioSet 527).

Writes model/sample-genres.csv (per file: top labels + target-genre scores) and
model/sample-genres-summary.md (per-folder aggregation).

Usage: classify_samples.py [roots...]  (default: MPC-SD Loops/Drums + Percussion)
"""
import csv, sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'model'))
from panns.models import Cnn14  # noqa: E402

LABELS = [r[2] for r in list(csv.reader(open(Path.home() / 'panns_data/class_labels_indices.csv')))[1:]]
IX = {l: i for i, l in enumerate(LABELS)}

GENRES = {
    'pop': ['Pop music', 'Dance music', 'Disco'],
    'rock': ['Rock music', 'Punk rock', 'Rock and roll'],
    'blues': ['Blues'],
    'ballad': ['Soul music'],
    'breakbeat': ['Hip hop music', 'Drum machine'],
    'dnb': ['Drum and bass'],
    'shanties': ['Folk music', 'Country'],
    'jazz': ['Jazz', 'Swing music'],
    'latin': ['Music of Latin America', 'Reggae'],
    'electronic': ['Electronic music'],
}

def load_model():
    m = Cnn14(sample_rate=32000, window_size=1024, hop_size=320, mel_bins=64,
              fmin=50, fmax=14000, classes_num=len(LABELS))
    ck = torch.load(HERE / 'model' / 'panns' / 'Cnn14.pth', map_location='cpu', weights_only=False)
    m.load_state_dict(ck['model'])
    m = m.float()
    m.eval()
    return m

def score(model, path):
    y, sr = sf.read(str(path), dtype='float32', always_2d=True)
    y = y.mean(axis=1)
    if sr != 32000:  # libsndfile resample via sf.read(sr=) not used; do linear interp
        idx = np.arange(0, len(y), sr / 32000.0)
        y = np.interp(idx, np.arange(len(y)), y)
    y = y.astype('float32')[:32000 * 10]  # cap 10 s; CNN14 conv weights are float32
    if len(y) < 64000:  # CNN14 pooling needs >= ~1 s of mel frames
        y = np.pad(y, (0, 64000 - len(y)))
    x = torch.from_numpy(y).unsqueeze(0)
    with torch.no_grad():
        out = model(x)['clipwise_output'].numpy()[0]  # already sigmoid-ed
    return out

def main():
    roots = [Path(p) for p in sys.argv[1:]] or [
        Path.home() / 'Desktop/MPC-SD/Samples/Loops/Drums',
        Path.home() / 'Desktop/MPC-SD/Samples/Percussion',
    ]
    model = load_model()
    rows = []
    files = [p for r in roots for p in sorted(r.rglob('*'))
             if p.suffix.lower() in ('.wav', '.aif', '.aiff') and p.is_file()]
    for n, p in enumerate(files):
        out = score(model, p)
        top = np.argsort(out)[::-1][:5]
        gs = {g: round(float(max(out[IX[l]] for l in ls)), 3) for g, ls in GENRES.items()}
        best = max(gs, key=gs.get)
        rows.append({'path': str(p), 'best': best,
                     'top5': '; '.join(f'{LABELS[i]}:{out[i]:.2f}' for i in top),
                     **{f'g_{g}': v for g, v in gs.items()}})
        if n % 200 == 0:
            print(f'{n}/{len(files)}', file=sys.stderr)
    with open(HERE / 'model/sample-genres.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # per-folder summary
    from collections import defaultdict
    agg = defaultdict(lambda: [0, defaultdict(float)])
    for r in rows:
        rel = Path(r['path']).relative_to(roots[0] if r['path'].startswith(str(roots[0])) else roots[1])
        key = str(rel.parts[0]) if len(rel.parts) > 1 else '(root)'
        agg[key][0] += 1
        for g in GENRES:
            agg[key][1][g] += r[f'g_{g}']
    with open(HERE / 'model/sample-genres-summary.md', 'w') as f:
        f.write('# MPC-SD sample genre scores (PANNs CNN14, mean per folder)\n\n')
        f.write('| Folder | n | ' + ' | '.join(GENRES) + ' | best |\n|---|---|' + '---|' * (len(GENRES) + 1) + '\n')
        for k in sorted(agg):
            cnt, sc = agg[k]
            means = [round(sc[g] / cnt, 2) for g in GENRES]
            best = max(GENRES, key=lambda g: sc[g])
            f.write(f'| {k} | {cnt} | ' + ' | '.join(map(str, means)) + f' | {best} |\n')
    print(f'wrote {len(rows)} rows', file=sys.stderr)

if __name__ == '__main__':
    main()