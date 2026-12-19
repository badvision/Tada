#!/usr/bin/env python3
"""Extract corpus-backed 2-bar bass & chord-comping templates per style.

Scans curated artist sets in data/lakh/clean_midi/ (+ data/pop909/POP909/ for
pop/ballad), extracts beat-relative 16th-note 2-bar bass (velocity, diatonic
degree delta, duration) and comping (velocity, texture kind, duration) grids,
clusters each style into K=4 distinct groove templates via k-means, and writes
model/accomp-patterns.json.

Usage: extract_accomp.py [cap_per_style=100]
"""
import json, math, sys
from pathlib import Path

import numpy as np
import pretty_midi

STEPS = 16
BARS = 2
T = STEPS * BARS  # 32 steps per 2-bar template
K = 4

LAKH = Path('data/lakh/clean_midi')
POP909 = Path('data/pop909/POP909')

ARTISTS = {
    'pop': ['Michael Jackson', 'Madonna', 'ABBA', 'Prince', 'George Michael',
            'Hall & Oates', 'Duran Duran', 'Tears for Fears', 'Cyndi Lauper', 'Bee Gees'],
    'rock': ['Led Zeppelin', 'Queen', 'The Rolling Stones', 'Foo Fighters',
             'Nirvana', 'Pearl Jam', 'Tom Petty', 'Fleetwood Mac', 'Bruce Springsteen', 'The Who'],
    'blues': ['B.B. King', 'Eric Clapton', 'Ray Charles', 'Chuck Berry',
              'ZZ Top', 'John Lee Hooker', 'Allman Brothers Band'],
    'ballad': ['Elton John', 'Billy Joel', 'Whitney Houston', 'Celine Dion',
               'Lionel Richie', 'Phil Collins', 'Mariah Carey', 'Carole King'],
    'breakbeat': ['James Brown', 'Rick James', 'Fatboy Slim', 'The Prodigy',
                  'Kool & The Gang', 'Earth, Wind & Fire', 'Stevie Wonder',
                  'Sly & The Family Stone', 'Herbie Hancock', 'Chic', 'Jamiroquai'],
    'dnb': ['The Prodigy', 'Moby', 'Orbital', 'Daft Punk'],
}

# Semitone delta (mod 12) -> nearest diatonic scale-degree delta
SEMI_TO_DEG = {
    0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4, 7: 4, 8: 5, 9: 5, 10: 6, 11: -1
}

BASS_PROGS = set(range(32, 40))
COMP_PROGS = set(range(0, 8)) | set(range(16, 32)) | set(range(88, 96))


def quantize_time(beats, t):
    bt = int(np.searchsorted(beats, t, side='right') - 1)
    if bt < 0:
        return None
    if bt + 1 < len(beats):
        frac = (t - beats[bt]) / max(beats[bt + 1] - beats[bt], 1e-9)
    else:
        frac = 0.0
    return (bt + frac) * 4.0


def extract_file(path, is_pop909=False):
    """Return lists of 2-bar bass records and 2-bar comp records."""
    try:
        pm = pretty_midi.PrettyMIDI(str(path))
    except Exception:
        return [], []
    beats = pm.get_beats()
    if len(beats) < 8:
        return [], []
    step_sec = float(np.median(np.diff(beats))) / 4.0
    if not (0.04 <= step_sec <= 0.35):
        return [], []

    bass_notes, comp_notes = [], []
    for inst in pm.instruments:
        if inst.is_drum:
            continue
        if is_pop909:
            if inst.name.upper() == 'PIANO':
                for n in inst.notes:
                    if n.velocity == 0:
                        continue
                    (bass_notes if n.pitch < 55 else comp_notes).append(n)
        else:
            if inst.program in BASS_PROGS:
                bass_notes.extend(n for n in inst.notes if n.velocity > 0)
            elif inst.program in COMP_PROGS:
                comp_notes.extend(n for n in inst.notes if n.velocity > 0)

    # Bin bass notes by bar -> step
    b_bars = {}  # bar -> {step: (vel, pitch, dur_steps)}
    for n in bass_notes:
        sf = quantize_time(beats, n.start)
        if sf is None:
            continue
        s_abs = int(round(sf))
        b, s = divmod(s_abs, STEPS)
        vel = n.velocity / 127.0
        dur = max(0.5, min(8.0, (n.end - n.start) / step_sec))
        d = b_bars.setdefault(b, {})
        if s not in d or vel > d[s][0]:
            d[s] = (vel, n.pitch, dur)

    # Bin comp notes by bar -> step -> list of (vel, pitch, dur_steps)
    c_bars = {}
    for n in comp_notes:
        sf = quantize_time(beats, n.start)
        if sf is None:
            continue
        s_abs = int(round(sf))
        b, s = divmod(s_abs, STEPS)
        vel = n.velocity / 127.0
        dur = max(0.5, min(8.0, (n.end - n.start) / step_sec))
        c_bars.setdefault(b, {}).setdefault(s, []).append((vel, n.pitch, dur))

    bass_pats, comp_pats = [], []
    if b_bars:
        max_b = max(b_bars)
        for b0 in range(0, max_b - BARS + 2, BARS):
            bars = [b_bars.get(b0 + i) for i in range(BARS)]
            if any(not x or len(x) < 2 for x in bars):
                continue
            vel_v = np.zeros(T, dtype=np.float32)
            deg_v = np.zeros(T, dtype=np.int8)
            dur_v = np.ones(T, dtype=np.float32)
            for bi, bd in enumerate(bars):
                # Estimate bar root from step 0 or lowest/loudest bass note
                if 0 in bd:
                    root_p = bd[0][1]
                else:
                    root_p = max(bd.values(), key=lambda x: x[0])[1]
                root_pc = root_p % 12
                for s, (vel, pitch, dur) in bd.items():
                    idx = bi * STEPS + s
                    vel_v[idx] = vel
                    diff = pitch - root_p
                    if diff >= 11 and (diff % 12) == 0:
                        deg = 7  # octave up
                    elif -3 <= diff < 0:
                        deg = -1  # step below root
                    else:
                        deg = SEMI_TO_DEG[(pitch - root_pc) % 12]
                    deg_v[idx] = deg
                    dur_v[idx] = dur
            if (vel_v > 0).sum() >= 4:
                bass_pats.append((vel_v, deg_v, dur_v))

    if c_bars:
        max_b = max(c_bars)
        for b0 in range(0, max_b - BARS + 2, BARS):
            bars = [c_bars.get(b0 + i) for i in range(BARS)]
            if any(not x or len(x) < 1 for x in bars):
                continue
            vel_v = np.zeros(T, dtype=np.float32)
            kind_v = np.zeros(T, dtype=np.int8)
            dur_v = np.ones(T, dtype=np.float32)
            for bi, cd in enumerate(bars):
                for s, notes in cd.items():
                    idx = bi * STEPS + s
                    vels = [x[0] for x in notes]
                    durs = [x[2] for x in notes]
                    pitches = sorted(set(x[1] for x in notes))
                    vel_v[idx] = float(np.mean(vels))
                    dur_v[idx] = float(np.median(durs))
                    # 1=full chord (>=3 notes), 2=dyad/upper stab (2 notes), 3=arp/single (1 note)
                    kind_v[idx] = 1 if len(pitches) >= 3 else (2 if len(pitches) == 2 else 3)
            if 2 <= (vel_v > 0).sum() <= 24:
                comp_pats.append((vel_v, kind_v, dur_v))

    return bass_pats, comp_pats


def kmeans_templates(pats, k=K, is_bass=True):
    """Cluster 2-bar patterns and pick real musical medoids per cluster.

    Using actual corpus medoids (within sane hit-density bounds and melodic
    variety for bass) preserves real human pocket, rests, velocity phrasing,
    and degree movement instead of smearing into modal 8th-note mush.
    """
    if not pats:
        return []
    # Filter to musical density window before clustering
    lo, hi = (4, 14) if is_bass else (3, 12)
    filt = []
    for p in pats:
        act = p[0] > 0
        nh = int(act.sum())
        if not (lo <= nh <= hi):
            continue
        if is_bass:
            if p[0][0] <= 0:  # anchored on beat 1
                continue
            if len(set(int(x) for x in p[1][act])) < 2:  # must move off root
                continue
        filt.append(p)
    if len(filt) >= k * 4:
        pats = filt

    X = np.stack([p[0] for p in pats], axis=0)  # [N, 32] velocities
    norms = np.linalg.norm(X, axis=1, keepdims=True) + 1e-6
    Xn = X / norms
    rng = np.random.default_rng(42)
    kk = min(k, len(X))
    centers = [Xn[rng.integers(len(Xn))]]
    for _ in range(1, kk):
        d2 = np.min([np.sum((Xn - c) ** 2, axis=1) for c in centers], axis=0)
        probs = d2 / (d2.sum() + 1e-9)
        centers.append(Xn[rng.choice(len(Xn), p=probs)])
    C = np.stack(centers, axis=0)
    for _ in range(25):
        labels = np.argmin(np.sum((Xn[:, None, :] - C[None, :, :]) ** 2, axis=2), axis=1)
        for j in range(kk):
            m = labels == j
            if m.any():
                c = Xn[m].mean(axis=0)
                C[j] = c / (np.linalg.norm(c) + 1e-6)

    order = sorted(range(kk), key=lambda j: int((labels == j).sum()), reverse=True)
    out = []
    for j in order:
        idxs = np.where(labels == j)[0]
        if len(idxs) == 0:
            continue
        # Pick the real pattern closest to the cluster centroid (medoid)
        dists = np.sum((Xn[idxs] - C[j]) ** 2, axis=1)
        best_i = int(idxs[int(np.argmin(dists))])
        vel_v, attr_v, dur_v = pats[best_i]
        vmax = float(vel_v.max()) or 1.0
        steps = []
        for s in range(T):
            if vel_v[s] <= 0:
                steps.append(None)
                continue
            # Normalize relative dynamics into [54..102]
            vel_i = int(round(54 + (float(vel_v[s]) / vmax) * 46))
            steps.append([vel_i, int(attr_v[s]), round(float(dur_v[s]), 2)])
        if is_bass and steps[0] is not None:
            steps[0][1] = 0
            steps[0][0] = max(steps[0][0], 92)
        out.append({'n': int(len(idxs)), 'steps': steps})
    return out


def collect_files(style, cap):
    files = []
    for artist in ARTISTS[style]:
        d = LAKH / artist
        if d.exists():
            files.extend((p, False) for p in sorted(d.glob('*.mid')))
    if style in ('pop', 'ballad') and POP909.exists():
        p9 = sorted(POP909.glob('*/*.mid'))
        # Spread across POP909 songs
        step = max(1, len(p9) // max(1, cap // 2))
        files = [(p, True) for p in p9[::step][:cap // 2]] + files
    if len(files) > cap:
        step = len(files) / cap
        files = [files[int(i * step)] for i in range(cap)]
    return files


def main():
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    result = {}
    for style in ('pop', 'rock', 'blues', 'ballad', 'breakbeat', 'dnb'):
        files = collect_files(style, cap)
        bp, cp = [], []
        for p, is_p9 in files:
            b, c = extract_file(p, is_p9)
            bp.extend(b)
            cp.extend(c)
        bass_t = kmeans_templates(bp, K, is_bass=True)
        comp_t = kmeans_templates(cp, K, is_bass=False)
        result[style] = {'n_files': len(files), 'n_bass': len(bp), 'n_comp': len(cp),
                         'bass': bass_t, 'comp': comp_t}
        print(f'{style:10s}: {len(files):3d} files | {len(bp):5d} bass / {len(cp):5d} comp 2-bars -> {len(bass_t)}/{len(comp_t)} templates',
              file=sys.stderr)
    out = Path('model/accomp-patterns.json')
    out.write_text(json.dumps(result, separators=(',', ':')))
    print(f'wrote {out} ({out.stat().st_size} bytes)', file=sys.stderr)


if __name__ == '__main__':
    main()
