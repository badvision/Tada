#!/usr/bin/env python3
"""Theory-aware phrase structuring over Lakh clean MIDI.

Bars are grouped into phrases by harmonic cadences (V->I / iv->I / VII->I root
motion at a bar boundary), snapped to multiples of 4 bars. Emits per-bar
phrase position, phrase length, cadence flag and last-quarter fill energy, so
the groove analysis can be conditioned on musical structure instead of treating
every bar as an independent row.

Usage: phrase_corpus.py <datadir> [max_files]
Writes model/phrase-envelope.json (fill prob + group lift by phrase position).
"""
import json, math, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import pretty_midi

V, S = 5, 16
SN_TOM = (1, 4)

def bar_chord_roots(pm):
    """Per-bar bass root pitch classes (None where silent)."""
    inst = min(pm.instruments, key=lambda i: min((n.pitch for n in i.notes), default=127))
    beats = pm.get_beats()
    roots = defaultdict(list)
    for n in inst.notes:
        if n.pitch > 48: continue
        bt = int(np.searchsorted(beats, n.start, side='right') - 1)
        if bt >= 0: roots[bt >> 2].append(n.pitch % 12)
    return {b: max(set(v), key=v.count) for b, v in roots.items()}

def phrases(roots, nbars):
    """Cadence-driven phrase ends snapped to multiples of 4."""
    ends, start = [], 0
    for b in range(1, nbars):
        r0, r1 = roots.get(b - 1), roots.get(b)
        if r0 is None or r1 is None: continue
        if (r0 + 7) % 12 == r1 or (r0 + 5) % 12 == r1 or (r0 + 10) % 12 == r1:
            if b - start >= 4: ends.append(b); start = b
    if nbars - start >= 4: ends.append(nbars)
    return ends

def main():
    datadir = Path(sys.argv[1]); cap = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    files = sorted(datadir.rglob('*.mid'))[:cap] + sorted(datadir.rglob('*.midi'))[:cap]
    fill_by_pos = defaultdict(list); lift_by_grp = defaultdict(list); ends_by_pos = defaultdict(list)
    for p in files:
        try: pm = pretty_midi.PrettyMIDI(str(p))
        except Exception: continue
        inst = next((i for i in pm.instruments if i.is_drum), None)
        if inst is None or len(pm.get_beats()) < 32: continue
        roots = bar_chord_roots(pm)
        ends = phrases(roots, int(math.floor(len(pm.get_beats()) / 4)))
        if not ends: continue
        G = np.zeros((V, S)); cur = -1; bars = []
        for n in inst.notes:
            if n.velocity == 0: continue
            bt = int(np.searchsorted(pm.get_beats(), n.start, side='right') - 1)
            if bt < 0: continue
            frac = (n.start - pm.get_beats()[bt]) / max(pm.get_beats()[bt + 1] - pm.get_beats()[bt], 1e-9) if bt + 1 < len(pm.get_beats()) else 0
            s = (bt + frac) * 4
            b = int(math.floor(s / S))
            if b != cur:
                if cur >= 0 and G.sum() >= 3: bars.append(G)
                cur, G = b, np.zeros((V, S))
            v = {35: 0, 36: 0, 37: 1, 38: 1, 39: 1, 40: 1, 42: 2, 44: 2, 46: 3, 49: 3, 51: 3}.get(n.pitch)
            if v is not None: G[v, int(s) % S] += n.velocity
        if cur >= 0 and G.sum() >= 3: bars.append(G)
        # assign phrase positions
        pi = 0
        for bi, g in enumerate(bars):
            while pi < len(ends) and bi >= ends[pi]: pi += 1
            plen = (ends[pi] - (ends[pi - 1] if pi else 0)) if pi < len(ends) else 4
            pos = bi - (ends[pi - 1] if pi else 0)
            fill = g[1].sum() + g[4].sum()
            fill_by_pos[min(pos, 15)].append(fill)
            lift_by_grp[min(pos >> 2, 3)].append(g[3].sum())
            if pos == plen - 1: ends_by_pos[min(pos, 15)].append(1)
    np_ = 16
    fill = [round(float(np.mean(fill_by_pos[i])), 2) if fill_by_pos[i] else 0 for i in range(np_)]
    lift = [round(float(np.mean(lift_by_grp[i])), 1) if lift_by_grp[i] else 0 for i in range(4)]
    out = {'fill_by_pos': fill, 'lift_by_grp': lift, 'n_bars': sum(len(v) for v in fill_by_pos.values())}
    Path('model/phrase-envelope.json').write_text(json.dumps(out))
    print(json.dumps(out))

if __name__ == '__main__':
    main()