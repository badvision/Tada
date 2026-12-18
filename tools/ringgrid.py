#!/usr/bin/env python3
"""Ring/polar re-reading of the eigenrhythm matrices.

A 16-step bar is 4 rings of 4 steps (one ring per beat group). Stacking rings
concentrically makes the bar a cycle: ring-to-ring rotation shows how a groove
moves around the beat, and fills become radial events (energy leaving the ring
lattice) instead of a tail on step 15.

Usage: ringgrid.py <corpus: gmd|egmd> <datadir> <genres...>
Writes model/ringgrid-<genre>.json and model/ringgrid-<genre>.svg (polar mean).
"""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from eigenrhythms import bars_from_midi, VOICE_MAP, V, STEPS

RING, IN = 4, 4

def rings(G):
    return G.reshape(V, RING, IN).transpose(1, 0, 2)  # [ring, voice, step-in-ring]

def analyse(bars):
    X = np.stack([rings(g) for g, _ in bars])            # [N,4,5,4]
    E = X.sum(axis=(2, 3))                               # [N,4] ring energy
    prof = E.mean(0)                                     # mean ring energy
    # rotational symmetry: best roll of ring b+1 onto ring b
    rot = []
    idx = np.arange(0, X.shape[0], 50)
    for b in range(RING):
        p = X[:, b].sum(2)[idx]                          # [M,4]
        q = X[:, (b + 1) % RING].sum(2)[idx]
        best, bk = -1, 0
        cs = []
        for i in range(len(idx)):
            if p[i].std() < 1e-9 or q[i].std() < 1e-9: continue
            cs.append([np.corrcoef(p[i], np.roll(q[i], k))[0, 1] for k in range(IN)])
        if cs:
            M = np.mean(cs, 0); bk = int(np.argmax(M)); best = float(M[bk])
        else: best, bk = 0.0, 0
        rot.append([round(best, 3), bk])
    # fills: snare (v1) or tom (v4) density in last ring vs earlier rings
    fill = X[:, 3, [1, 4]].sum((1, 2))
    base = X[:, :3, [1, 4]].sum((1, 2, 3)) / 3
    has = fill > base + 0.5
    grad = (E[:, 3] - E[:, 0])                           # end-vs-start energy
    return dict(prof=[round(float(x), 2) for x in prof], rot=rot,
                fill_bars=int(has.sum()), fill_ratio=round(float(has.mean()), 3),
                grad_with=round(float(grad[has].mean()), 2) if has.any() else 0.0,
                grad_without=round(float(grad[~has].mean()), 2) if (~has).any() else 0.0)

def svg(genre, prof):
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">',
         f'<text x="100" y="12" text-anchor="middle" font-size="10">{genre} ring energy</text>']
    cx = cy = 100
    for r in range(RING):
        rad = 22 + r * 18
        s.append(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="#555" stroke-width="0.5"/>')
        for i in range(IN):
            a = (r * IN + i) / 16 * 2 * np.pi - np.pi / 2
            x2, y2 = cx + np.cos(a) * (rad + prof[r] * 4), cy + np.sin(a) * (rad + prof[r] * 4)
            s.append(f'<line x1="{cx + np.cos(a) * rad:.1f}" y1="{cy + np.sin(a) * rad:.1f}" '
                     f'x2="{x2:.1f}" y2="{y2:.1f}" stroke="#e08a92" stroke-width="2"/>')
    return ''.join(s) + '</svg>'

def iter_files(corpus, datadir, genres):
    import csv
    if corpus == 'gmd':
        root = datadir / 'groove'
        info = {r['midi_filename']: r for r in csv.DictReader(open(root / 'info.csv'))}
        files = sorted(root.rglob('*.mid'))
    else:
        root = datadir
        info = {r['midi_filename']: r for r in csv.DictReader(open(datadir / 'e-gmd-v1.0.0.csv'))}
        files = sorted(datadir.rglob('*.midi'))
    for p in files:
        row = info[str(p.relative_to(root))]
        if row['style'].split('/')[0] in genres:
            yield p

def bars_for(corpus, datadir, genre, cap=4000):
    bars = []
    for p in iter_files(corpus, datadir, {genre}):
        bars += bars_from_midi(p)
        if len(bars) >= cap: break
    return bars

def main():
    corpus, datadir = sys.argv[1], Path(sys.argv[2])
    for genre in sys.argv[3:]:
        bars = bars_for(corpus, datadir, genre)
        if not bars: print(genre, 'no bars'); continue
        a = analyse(bars)
        Path('model').mkdir(exist_ok=True)
        Path(f'model/ringgrid-{genre}.json').write_text(json.dumps(a))
        Path(f'model/ringgrid-{genre}.svg').write_text(svg(genre, a['prof']))
        print(genre, a)

if __name__ == '__main__':
    main()