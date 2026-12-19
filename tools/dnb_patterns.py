#!/usr/bin/env python3
"""Canonical DnB core-pattern bank (per the 16-step catalog): two-step baseline
plus ghost-shuffle, rolling/liquid, jump-up, halftime and amen overlays as
5x16 int8 deltas, so the DnB style is pattern-anchored instead of tempo-filtered.

Usage: dnb_patterns.py > model/dnb-patterns.json
"""
import json
import numpy as np

V, S = 6, 16
K, SN, CH, OH, PE = 0, 1, 2, 3, 4

def mat(kicks=(), snares=(), hats=(), ghosts=(), rides=(), oh=()):
    m = np.zeros((V, S), int)
    for s in kicks: m[K, s] = 127
    for s in snares: m[SN, s] = 127
    for s in hats: m[CH, s] = 100
    for s in ghosts: m[SN, s] = 60
    for s in rides: m[OH, s] = 90
    for s in oh: m[OH, s] = 110
    return m

E8 = range(0, 16, 2)
OFF = range(2, 16, 4)
PATS = {
    'two-step':  mat(kicks=(0, 10), snares=(4, 12), hats=E8),
    'shuffle':   mat(kicks=(0, 10), snares=(4, 12), hats=E8, ghosts=(2, 7, 9, 15)),
    'rolling':   mat(kicks=(0, 6), snares=(4, 12), hats=range(16)),
    'jump-up':   mat(kicks=(0, 10), snares=(4, 12), hats=OFF),
    'halftime':  mat(kicks=(0, 10), snares=(8,), hats=(0, 4, 8, 12)),
    'amen':      mat(kicks=(0, 2, 10, 11), snares=(4, 12), ghosts=(7, 15), rides=E8),
}
base = PATS['two-step']
out = {'names': list(PATS), 'base': base.tolist(),
       'deltas': {k: (v - base).tolist() for k, v in PATS.items()}}
print(json.dumps(out))