#!/usr/bin/env python3
"""4-bar pattern eigenrhythm extraction (4 bars x 5 voices x 16 steps = 320 dims).

Extracts contiguous 4-bar patterns (stride 4) from GMD + E-GMD per genre,
computes mean-centered sign-aligned SVD over the 320-dim pattern space, and
augments model/banks.json with pat_mu[4][80], pat_vecs[6][4][80],
n_patterns, and pat_var_explained while preserving 1-bar mu/vecs.
"""
import csv, json, math, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pretty_midi

sys.path.insert(0, str(Path(__file__).parent))
from eigenrhythms import VOICE_MAP, V, STEPS, svd_bank

PAT_BARS = 4

def patterns_from_midi(path):
    """Return list of contiguous 4-bar pattern matrices [4, 5, 16]."""
    try:
        pm = pretty_midi.PrettyMIDI(str(path))
    except Exception:
        return []
    inst = next((i for i in pm.instruments if i.is_drum), None)
    if inst is None:
        return []
    beats = pm.get_beats()
    if len(beats) < 8:
        return []
    bars = {}
    for note in inst.notes:
        if note.velocity == 0:
            continue
        v = VOICE_MAP.get(note.pitch)
        if v is None:
            continue
        bt = int(np.searchsorted(beats, note.start, side='right') - 1)
        if bt < 0:
            continue
        frac = (note.start - beats[bt]) / max(beats[bt + 1] - beats[bt], 1e-9) if bt + 1 < len(beats) else 0.0
        step_float = (bt + frac) * 4.0
        b = int(math.floor(step_float / STEPS))
        if b not in bars:
            bars[b] = np.zeros((V, STEPS))
        s = int(round(step_float)) % STEPS
        vel = note.velocity / 127.0
        if vel > bars[b][v, s]:
            bars[b][v, s] = vel

    if not bars:
        return []
    max_b = max(bars.keys())
    pats = []
    for b0 in range(0, max_b - PAT_BARS + 2, PAT_BARS):
        block = [bars.get(b0 + i) for i in range(PAT_BARS)]
        if all(g is not None and g.sum() >= 3 for g in block):
            pats.append(np.stack(block, axis=0))  # [4, 5, 16]
    return pats

def collect_files():
    gmd_root = Path('data/gmd/groove')
    gmd_info = {r['midi_filename']: r for r in csv.DictReader(open(gmd_root / 'info.csv'))}
    egmd_root = Path('data/egmd/e-gmd-v1.0.0')
    egmd_info = {r['midi_filename']: r for r in csv.DictReader(open(egmd_root / 'e-gmd-v1.0.0.csv'))}

    by = defaultdict(list)
    for root, info, glob_pat in ((gmd_root, gmd_info, '*.mid'), (egmd_root, egmd_info, '*.midi')):
        for p in sorted(root.rglob(glob_pat)):
            row = info[str(p.relative_to(root))]
            g = row['style'].split('/')[0]
            bpm = float(row['bpm'])
            if g in ('pop', 'rock', 'blues'):
                by[g].append(p)
            if bpm <= 95:
                by['ballad'].append(p)
            if g in ('funk', 'soul', 'hiphop') or (g == 'dance' and 120 <= bpm <= 160):
                by['breakbeat'].append(p)
            if (g in ('funk', 'dance', 'hiphop') and bpm >= 140) or bpm >= 165:
                by['dnb'].append(p)

    lakh = Path('data/lakh/clean_midi')
    for artist in ('James Brown', 'Rick James', 'Fatboy Slim', 'The Prodigy'):
        d = lakh / artist
        if d.exists():
            for p in sorted(d.glob('*.mid')):
                by['breakbeat'].insert(0, p)
                if artist == 'The Prodigy':
                    by['dnb'].insert(0, p)
    return by

def main():
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 600
    banks = json.loads(Path('model/banks.json').read_text())
    banks = {k: v for k, v in banks.items() if isinstance(v, dict)}
    by = collect_files()

    for genre in ('pop', 'rock', 'blues', 'ballad', 'breakbeat', 'dnb'):
        ps = by[genre][:cap]
        rows = []
        for p in ps:
            for pat in patterns_from_midi(p):
                rows.append(pat.reshape(-1))  # 320
        X = np.array(rows, dtype=np.float64)
        mu, vecs, _, var = svd_bank(X, k=6)
        b = banks[genre]
        b['n_patterns'] = int(len(X))
        b['pat_var_explained'] = [round(float(v), 4) for v in var[:6]]
        D = V * STEPS
        b['pat_mu'] = [[round(float(x), 4) for x in mu[i*D:(i+1)*D]] for i in range(PAT_BARS)]
        b['pat_vecs'] = [
            [[round(float(x), 4) for x in vecs[k][i*D:(i+1)*D]] for i in range(PAT_BARS)]
            for k in range(6)
        ]
        print(f'{genre}: {len(X)} 4-bar patterns from {len(ps)} files, var[:4]={b["pat_var_explained"][:4]}')

    Path('model/banks.json').write_text(json.dumps(banks))
    print('Wrote model/banks.json')

if __name__ == '__main__':
    main()
