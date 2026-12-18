# SMK-37 Eigenrhythm Guide — research notes

**Artifact**: `SMK37_Eigenrhythm_MIDI_Datasets.pdf` (5 pages, "M-VAVE SMK-37 Custom Firmware DSP & Eigenrhythm Reference (v2)")
**Provenance**: shared to a work Slack group, re-downloaded 2026-12-17; original copy dated 2026-12-01 in `~/Downloads` (duplicate `… (1).pdf` left there).
**Relevance**: reference methodology for Tada's auto-accompaniment work — 1980s Casio-style keyboards (Tada Kashio / Casio inspiration), targeting M-VAVE SMK-37 custom firmware on JieLi AC791N.

## Contents

1. **Curated symbolic MIDI corpora** for eigenrhythm extraction (PCA/SVD):
   - Magenta Groove MIDI Dataset (GMD, 13.6 h, CC BY 4.0) — human micro-timing; E-GMD (444 h) for style-specific banks
   - Metacreation GigaMIDI / Drum Space (1.4M+ files, genre-tagged)
   - Lakh MIDI (LMD-Clean, 17,413 multi-track) — 1980s pop/synth-pop/disco phrasing
   - Discover MIDI / Free Loop Archives — quantized 1–2 bar patterns, PD/CC0
   - Bank→dataset mapping table (Super-Charged 80s Casio, Afro-Latin & Polyrhythm, etc.) with expected eigenvector axes
2. **GM drum reduction map**: collapse Channel-10 notes into 4–5 canonical voices (Kick 35/36; Snare/Clap/Rim 37–40; Closed Hat/Shaker 42,44,54,69,70,82; Open Hat/Cymbal 46,49,51–53,55,57,59; Toms/Latin 41,43,45,47,48,50,60–68). note_on only, velocity > 0.
3. **SVD matrix construction**: beat-relative normalization to 16th-note grid; 4/4 guard, odd meters to separate bank; 16-step bar quantization; max-velocity collision pooling; optional signed micro-timing channel T[v,s]; flatten to D = 16×V rows, prune bars < 3 hits.
4. **Decomposition & export**: mandatory column-wise mean centering; economy SVD, top K = 4–6 (70–85% variance); deterministic sign alignment (largest-|element| positive); Q1.7 int8 quantization (×127) — μ + 6 eigenvectors × 4 voices = 448 bytes flash; AC791N reconstruction snippet (Q8.7 slider weights); runtime thresholds — core pocket ≥ 95 always triggers, ghost zone 45–94 probabilistic, phrase fills on bars 4/8 via density/syncopation offsets.