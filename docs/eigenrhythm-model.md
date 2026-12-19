# Tada eigenrhythm model — slider-mapped style variation for SMK-37 auto-accompaniment

Status: model v1 (2026-12-17). Data: `data/`, pipeline: `tools/eigenrhythms.py`, banks: `model/banks.json`.
Hardware: M-VAVE SMK-37 (JieLi AC791N, 1 MiB flash). 8 linear faders (2 banks × 4, 7-bit CC,
reassignable; chad37 default CC 20–27), 16 endless encoders, 32 pads. See `research/` for the
source guide (SMK37_Eigenrhythm_MIDI_Datasets.pdf) and PT-80 mechanics.

## 1. Datasets (verified 2026-12-17)

| Corpus | License | Size | Local | Feeds |
|---|---|---|---|---|
| Groove MIDI (GMD), Magenta | CC BY 4.0 | 3.1 MB midionly | `data/gmd/groove/` (1,150 files, 18 genre labels) | human micro-timing, all labelled genres |
| Expanded GMD (E-GMD) | CC BY 4.0 | 103 MB midi | `data/egmd/e-gmd-v1.0.0/` (45,537 files) | primary bank source; rock 200k bars |
| Groove2Groove | CC BY-NC 4.0 | 236 MB | `data/groove2groove/` | 3k style accompaniments (chord-conditioned) |
| POP909 | MIT repo / research-use songs | 50 MB | `data/pop909/` | pop/ballad chord+beat grid (no drums) |
| GigaMIDI (drums-only parquets) | fair-dealing research | 471 MB subset | not downloaded | all genres, unlabeled |
| Lakh MIDI clean | CC BY 4.0 | 223 MB | not downloaded | 80s pop/rock/blues phrasing |
| Discover MIDI | CC BY-NC-SA 4.0 | 27.4 GiB | repo clone only | quantized 1/2-bar patterns |
| Drum Space | MIT | 8.2 MB | not downloaded | synthetic electro grooves |
| Swara drum groove pack | royalty-free | small | not downloaded | 16 labeled genres, instant style bank |
| Mudcat MIDIs / Nottingham | site terms / GPL-3 mirror | small | not downloaded | shanty/folk melodies (no drums) |

Shanties/drinking songs: **gap** — no drum+chord corpus exists. Plan: Mudcat/Nottingham melodies
+ hand-written chord grids + bank derived from `ballad`/`country` banks with tempo ~90–120.

## 2. Pipeline (implements guide §§2–4)

GM channel-10 notes → 6 canonical voices (kick/snare/clap/chat/ohat/toms; clap = GM 39 split out of the snare family) → beat-relative 16th grid,
4/4 only, max-velocity pooling per (voice, step), bars with <3 hits pruned → column mean μ →
economy SVD → top-6 eigenrhythms, sign-aligned (max-|elem| > 0) → int8 Q1.7 (×127).
Micro-timing channel T[v,s] ∈ [−0.5,0.5] retained for the swing/humanize DOF.

## 3. Per-genre banks (`model/banks.json`)

K = 6 axes; first four are the slider axes. var = top-4 explained variance.

| Bank | Source | Bars | var1–4 | e1 | e2 | e3 | e4 |
|---|---|---|---|---|---|---|---|
| pop | E-GMD pop | 12,703 | .24/.10/.08/.06 | backbeat snare 2&4 | off-beat hat drive | downbeat open hat | back-half tom fill |
| rock | E-GMD rock | 200,560 | .12/.09/.07/.06 | downbeat open hat | backbeat snare + kick-on-3 | kick 1&3 + tom push | 8th closed hats |
| blues | E-GMD blues | 3,830 | .24/.13/.06/.05 | shuffle open-hat 8ths | downbeat OH + tom push | tom/snare syncopation | backbeat snare |
| ballad | E-GMD pop ≤95 bpm | 3,068 | .26/.12/.07/.06 | bar-end OH/tom swells | tom fill + snare push | OH 8ths | back-half fill |
| breakbeat | E-GMD 130–160 bpm | 82,324 | .14/.09/.08/.06 | backbeat snare + ghosts | backbeat + off-beat OH | mid-bar snare syncopation | late-bar fill |
| dnb | E-GMD ≥160 bpm | 60,240 | .15/.10/.08/.05 | backbeat + off-beat OH | tom fills | kick syncopation (off-2) | 16th hats + kick |
| shanties | — | — | — | gap; derive from ballad/country @90–120 bpm | | | |

dnb/breakbeat are tempo-defined (no genre labels exist in GMD/E-GMD); label-quality caveat noted.

## 4. Slider mapping (≥4 DOF, 7 continuous)

| Control | CC (chad37) | DOF | Range |
|---|---|---|---|
| F1–F4 | 20–23 | eigen-axes e1–e4 of active bank | 64 = 0; ±1 in Q1.7 |
| K5 | knob 4 | fine tempo ±30% around transport bpm | bipolar |
| F6 | 25 | style/variation blend (crossfade bank↔variation pattern) | 0–1 |
| F7 | 26 | swing/humanize: morph T channel, ghost-zone width | 0–1 |
| F8 | 27 | 5th axis e5 or fill propensity | ±1 / 0–1 |
| Mod wheel | 1 | overall intensity (velocity scale) | 0–1 |

Fader midpoint = zero contribution, so centering the faders returns the mean groove μ.
Resolution: 128 fader steps ≥ int8 Q1.7's 127 levels. Encoders (relative) step styles/pads select.

## 5. Playback architecture (PT-80 lineage, modernized)

Sound engine: eigenrhythm steps trigger **kit one-shots**, not loops — `kit/` +
`firmware/drum_kit.h` are the sequenced voice source (note → alternates, round-robin or
velocity-picked). Loop classification (`model/sample-genres*.csv`) is a deferred groove-texture
layer, not part of the step sequencer.

PT-80 (1984): 12 chord pads (7 roots × maj/min/7/min7), latched chord, 12 one-button styles,
single fill-in button (re-press playing style), 20-step tempo, chord+bass+drums glued.
Tada keeps: chord latch semantics, style-as-bank, fill-on-retrigger, synchro-start.
Modernizes: bar-synced morph between banks (F6) instead of hard style switch; probabilistic
ghost zone (45 ≤ score < 95) from the guide; micro-timing morph (F7); per-layer mutes;
fine tempo on knob K5 (±30%) + transport TEMPO ±; chord-inversion voicing with bass following; fills auto-triggered
at bars 4/8 with density/syncopation offsets; registration memory per song slot.

Reconstruction per 16th step (guide §4, Q8.7):
`score = (μ[idx]<<7) + Σ_k w[k]·e_k[idx]`, `w[k] = (fader[k]−64)·4` → int16; ≥95 trigger,
45–94 probabilistic, else rest.

## 6. Firmware export

Banks are 6 voices × 16 steps = 96 dims: μ + 6 vecs = 672 bytes int8 per genre (guide's 448 B
figure assumed 4 voices). 6 genre banks ≈ 4 KiB — fits 1 MiB flash with room for chord tables.
Export script: `tools/export_eigenrhythms.py` (pending) emits `eigenrhythms.h`.

## 7. Next steps

1. Shanty bank from Mudcat + manual grids.
2. GigaMIDI drums-only subset for unlabeled 80s/electro phrasing; LMD-clean for period pop.
3. `export_eigenrhythms.py` + AC791N C header; on-device A/B vs fixed patterns.
4. Validate axes perceptually: sweep F1–F4 at fixed μ, confirm each axis reads as its name.
## DnB pattern-anchored bank (2026-12-18)

Tempo-filtered SVD under-represents DnB's discrete identities, so `dnb` now uses
`model/dnb-patterns.json` (gen: `tools/dnb_patterns.py`): base = two-step
(kick 1,11 / snare 5,13 / 8th hats); deltas = ghost-shuffle (ghosts 3,8,10,16),
rolling/liquid (kick 1,7 + 16th tops), jump-up (off-beat hats), halftime
(snare 9, quarter hats), amen (off-grid kicks 1,3,11,12 + 8th rides).
F1–F4 morph the first four deltas; K8 selects the base pattern; K6 rolls the
bar around the 4-ring lattice; K7 adds radial snare/tom energy in ring 3.

## Canonical Rhythm Structure: Beat → Bar → Pattern → Sequence (2026-12-18)

- **Beat**: 1 quarter note = 4 sixteenth-note steps.
- **Bar (Measure)**: 4 beats = 16 steps (`01..16`).
- **Pattern**: 4 bars (`Pat 1/4 .. 4/4`) = 16 beats = 64 steps. `tools/eigenrhythms_4bar.py` fits 320-dim SVD (`pat_mu[4][80]`, `pat_vecs[6][4][80]`) over contiguous 4-bar patterns.
- **Sequence**: 4 patterns (`seqPat = (bar >> 2) % 4`) = 16 bars = 64 beats = 256 steps, overlaid on top of the 4-bar pattern cycle (sequence-level open-hat lift + sequence-end turnaround weight).
- LCD displays `Pat <1..4>/4 Beat <1..4>/4 <01..16>/16` with a 4×4 beat-grouped dot strip, synced to audio playback.

## Theory-aware 4-bar pattern corpus (2026-12-18)

Lakh MIDI clean (CC BY 4.0, shallow clone at `data/lakh`) supplies song-length
files with real harmony. `tools/phrase_corpus.py` anchors bars to harmonic
cadences (`V->I`, `iv->I`, `VII->I` bass root motion at bar boundaries) and
measures turnaround fills (beat-4 toms + off-beat snares) and open-hat lift
across the 4 bars of a pattern (`fill_by_bar[0..3]`, `lift_by_bar[0..3]`) in
`model/phrase-envelope.json`. The UI overlays this 4-bar envelope with the
4-pattern sequence index `seqPat`.
