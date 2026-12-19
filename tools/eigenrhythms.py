#!/usr/bin/env python3
"""Eigenrhythm extraction per the SMK-37 guide (research/SMK37_Eigenrhythm_MIDI_Datasets.pdf).

GM drum reduction -> beat-relative 16-step bars -> mean-centered SVD per genre ->
top-K eigenrhythms, sign-aligned, int8 Q1.7 export.

Usage:
  eigenrhythms.py gmd   <datadir> <out.json> [genres...]
  eigenrhythms.py egmd  <datadir> <out.json> [genres...]
"""
import csv, json, math, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pretty_midi

# Canonical voices: kick, snare/rim, clap, closed hat/shaker, open hat/cymbal, toms/latin
VOICE_MAP = {}
for n in (35, 36): VOICE_MAP[n] = 0
for n in (37, 38, 40): VOICE_MAP[n] = 1
VOICE_MAP[39] = 5
for n in (42, 44, 54, 69, 70, 82): VOICE_MAP[n] = 2
for n in (46, 49, 51, 52, 53, 55, 57, 59): VOICE_MAP[n] = 3
for n in (41, 43, 45, 47, 48, 50, 60, 61, 62, 63, 64, 65, 66, 67, 68): VOICE_MAP[n] = 4
V = 6
STEPS = 16

def bars_from_midi(path):
    """Return list of (G[5,16] float, T[5,16] float) bars with >=3 hits."""
    try:
        pm = pretty_midi.PrettyMIDI(str(path))
    except Exception:
        return []
    inst = next((i for i in pm.instruments if i.is_drum), None)
    if inst is None:
        return []
    beats = pm.get_beats()  # quarter-note beat times (s)
    if len(beats) < 2:
        return []
    out = []
    G = np.zeros((V, STEPS)); T = np.zeros((V, STEPS))
    cur_bar = -1
    for note in inst.notes:
        if note.velocity == 0:
            continue
        v = VOICE_MAP.get(note.pitch)
        if v is None:
            continue
        # beat position of note onset
        bt = int(np.searchsorted(beats, note.start, side='right') - 1)
        if bt < 0:
            continue
        if bt + 1 < len(beats):
            frac = (note.start - beats[bt]) / max(beats[bt + 1] - beats[bt], 1e-9)
        else:
            frac = 0.0
        step_float = (bt + frac) * 4.0  # 16th-note grid
        bar = int(math.floor(step_float / STEPS))
        if bar != cur_bar:
            if cur_bar >= 0 and G.sum() >= 3:
                out.append((G.copy(), T.copy()))
            G = np.zeros((V, STEPS)); T = np.zeros((V, STEPS)); cur_bar = bar
        s = int(round(step_float)) % STEPS
        vel = note.velocity / 127.0
        if vel > G[v, s]:
            G[v, s] = vel
            T[v, s] = step_float - round(step_float)
    if cur_bar >= 0 and G.sum() >= 3:
        out.append((G.copy(), T.copy()))
    return out

def svd_bank(X, k=6):
    mu = X.mean(axis=0)
    Xc = X - mu
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    var = (S ** 2) / (S ** 2).sum()
    vecs = Vt[:k].copy()
    for i in range(k):  # deterministic sign: largest-|elem| positive
        j = int(np.argmax(np.abs(vecs[i])))
        if vecs[i][j] < 0:
            vecs[i] = -vecs[i]
    return mu, vecs, S, var

def main():
    kind, datadir, outpath = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    args = sys.argv[4:]
    genres = None
    bpm_min, bpm_max = 0, 10**9
    styles = None
    as_name = None
    for a in args:
        if a.startswith('--bpm-min='): bpm_min = float(a.split('=')[1])
        elif a.startswith('--bpm-max='): bpm_max = float(a.split('=')[1])
        elif a.startswith('--styles='): styles = set(a.split('=', 1)[1].split(','))
        elif a.startswith('--as='): as_name = a.split('=', 1)[1]
        else: (genres := genres or set()).add(a)
    if kind == 'gmd':
        root = datadir / 'groove'
        info = {r['midi_filename']: r for r in csv.DictReader(open(datadir / 'groove' / 'info.csv'))}
        files = sorted(root.rglob('*.mid'))
    else:
        root = datadir
        info = {r['midi_filename']: r for r in csv.DictReader(open(datadir / 'e-gmd-v1.0.0.csv'))}
        files = sorted(datadir.rglob('*.midi'))
    label = lambda p: info[str(p.relative_to(root))]['style'].split('/')[0]
    by = defaultdict(list)
    for p in files:
        row = info[str(p.relative_to(root))]
        g = row['style'].split('/')[0]
        if genres is not None and g not in genres:
            continue
        if styles is not None and row['style'] not in styles:
            continue
        bpm = float(row['bpm'])
        if not (bpm_min <= bpm <= bpm_max):
            continue
        by[g].append(p)
    result = {}
    rows_by = defaultdict(list)
    files_by = defaultdict(int)
    for g, ps in sorted(by.items()):
        for p in ps:
            for G, _ in bars_from_midi(p):
                rows_by[as_name or g].append(G.reshape(-1))
            files_by[as_name or g] += 1
    for name, rows in sorted(rows_by.items()):
        X = np.array(rows)
        if len(X) < 50:
            continue
        mu, vecs, S, var = svd_bank(X, 6)
        result[name] = {
            'n_bars': int(len(X)), 'n_files': files_by[name],
            'var_explained': [round(float(x), 4) for x in var[:6]],
            'mu': [round(float(x), 4) for x in mu],
            'vecs': [[round(float(x), 4) for x in row] for row in vecs],
        }
        print(f"{name}: {files_by[name]} files {len(X)} bars var6={var[:6].round(3)}", file=sys.stderr)
    json.dump(result, open(outpath, 'w'), indent=1)
    print(f"wrote {outpath} ({len(result)} genres)", file=sys.stderr)

if __name__ == '__main__':
    main()