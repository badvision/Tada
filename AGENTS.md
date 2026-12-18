# Tada

Auto-accompaniment project inspired by 1980s Casio keyboards (named for Tada Kashio, Casio founder). Target hardware: M-VAVE SMK-37 custom firmware on JieLi AC791N.

## Research

- `research/SMK37_Eigenrhythm_MIDI_Datasets.pdf` — "M-VAVE SMK-37 Custom Firmware DSP & Eigenrhythm Reference (v2)": MIDI corpora for eigenrhythm SVD, GM drum reduction map, 16-step quantization, int8 fixed-point export for AC791N. Provenance and contents summary in `research/SMK37-eigenrhythm-notes.md`.

## Model

- `docs/eigenrhythm-model.md` — v1 model: verified dataset inventory, per-genre eigenrhythm banks (pop/rock/blues/ballad/breakbeat/dnb; shanties = gap), 7-DOF slider mapping (F1–F8, CC 20–27), PT-80-lineage playback architecture, int8 export budget.
- `model/banks.json` — final target banks; `model/gmd-banks.json`, `model/egmd-banks.json` — full 18/17-genre extractions.
- **Canonical rhythm hierarchy**: **1 Beat** = 4 sixteenth-note steps; **1 Bar (Measure)** = 4 beats = 16 steps (`01..16`); **1 Pattern** = 4 bars = 16 beats = 64 steps (`Pat 1/4`); **1 Sequence** = 4 patterns = 16 bars = 64 beats = 256 steps (4-bar patterns overlaid across the 4-pattern sequence).
- `tools/eigenrhythms.py` — 1-bar SVD pipeline (GM reduction → 16-step grid → mean-centered SVD → sign-aligned int8); supports `--bpm-min/--bpm-max/--styles/--as` filters.
- `tools/eigenrhythms_4bar.py` — 4-bar pattern (320-dim) SVD extractor over GMD/E-GMD (`funk`/`soul`/`hiphop` + Lakh James Brown, Rick James, Fatboy Slim, The Prodigy for `breakbeat`/`dnb`), adding `pat_mu[4][80]` and `pat_vecs[6][4][80]` to `model/banks.json`.
- `tools/phrase_corpus.py` — cadence-anchored 4-bar pattern envelope (`fill_by_bar`, `lift_by_bar`) over `data/lakh/` → `model/phrase-envelope.json`.
- `tools/export_eigenrhythms.py` — banks.json → `firmware/eigenrhythms.h` (int8 Q1.7 arrays + Q8.7 step-score helper; verified with cc -fsyntax-only).
- `tools/classify_samples.py` — PANNs CNN14 (AudioSet 527) genre scoring of MPC-SD drum loops/percussion → `model/sample-genres.csv` + per-folder summary + `model/sample-picks.md`. Loops are a deferred groove-texture layer; the step sequencer fires `kit/` one-shots, not loops. Weights/labels in `model/panns/`.
- `data/` — gmd/ (1,150 MIDI), egmd/ (45,537 MIDI), groove2groove/, pop909/, discover-midi/repo.
- `firmware/eigenrhythms.h` — generated C header, 6 banks × 7 × 80 int8 = 3,360 bytes.
- `kit/` + `model/kit-manifest.json` + `firmware/drum_kit.h` — GM-map-arranged one-shot kit (24 notes × 5 alternates, 120 files, 19 MB) built from MPC-SD Percussion by `tools/build_kit.py`; note→alternates lookup tables in the header for patch swapping.
- Sample source: `~/Desktop/MPC-SD/Samples/` (Loops/Drums 2,462 files, Percussion 974).
- `ui/smk37.html` — SMK-37 lookalike explorer matching the red hardware layout: pitch/mod wheels (spring-back), LCD + 6 buttons (knob/fader bank, style <>, octave ±), 8-knob row over 8×2 pads, 4 labeled axis faders over 6×2 buttons (ARP/REPEAT/SCALE/CHORD/GLOBE/BT/PATCH/PARA/FX/SEQ/PLAY/REC), 37 keys (zxcvbnm,. = C2–D3, qwertyuiop = C3–E4); runs the eigenrhythm sequencer firing kit one-shots. Serve from repo root: `python3 -m http.server 8737`.