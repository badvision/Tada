# Tada

An eigenrhythm auto-accompaniment engine, inspired by the 1980s Casio PT-series keyboards (PT-80 et al.) and named for **Tadao Kashio**, Casio's founder. The PT keyboards latched four chord buttons and let a handful of rhythm styles accompany you; Tada keeps that idea — latched chord, one-button styles — but derives the accompaniment from data instead of hand-written patterns, and adds eight faders/knobs of live variation.

**Live demo:** https://badvision.github.io/Tada/ (the panel itself: [`ui/smk37.html`](ui/smk37.html))

## The idea

- **Eigenrhythms.** Every genre's groove is reduced to a 16-step × 5-voice matrix (kick/snare/hats/OH/perc), mean-centered and SVD-decomposed. The top six eigenvectors *are* the style: e1 = backbeat, e2 = off-beat hats, e3 = downbeat crash, etc. Fitting is a linear score — no state machines, no pattern tables.
- **Sliders as DOF.** Four faders morph the four dominant eigen-axes of the active style; knobs add swing, ghost-note density, fill probability and intensity. The rhythm you hear is `mean + Σ wᵢ·eᵢ`, quantized to int8 (Q1.7) for firmware.
- **PT-80 ergonomics.** Latched chord (keys select it, beat-quantized so transitions don't clash), `«`/`»` style buttons, one-button start, fill-on-demand, tempo ±. Modernized with per-style basslines (boogie-walk for blues, 8th pulse for rock, syncopated figures for dnb) and eigen-locked chord comping.
- **Real samples.** Drums are MPC-SD one-shots arranged in GM patch order (`kit/`); bass and keys are real bass/keyboard samples, not oscillators.

## Controls

| Control | Action |
|---|---|
| **SEQ PLAY** (or `space`) | Start/stop the auto-accompaniment |
| **`«` / `»`** (bottom pad row) | Previous / next style (pop, rock, breakbeat, dnb, blues, ballad) |
| **Keys** `z x c v b n m , .` | C2 D2 E2 F2 G2 A2 B2 C3 D3 — latches the chord (quantized to the next beat while playing) |
| **Keys** `q w e r t y u i o p` | C3 D3 E3 F3 G3 A3 B3 C4 D4 E4 |
| **Mouse** | Click keys/pads; hover + wheel over any knob/fader to nudge it |
| **F1–F4** | Eigen-axis morphs of the active style (labels show what each axis is) |
| **K1–K4** | Swing · ghost notes · fill probability · intensity |
| **K5** | Fine tempo (±30% around the transport bpm) |
| **K6** | Ring rotation: rolls the bar's groove around the 4-beat ring lattice (0–3 steps, crossfaded) |
| **K7** | Radial fill gain: adds snare/tom energy in the last ring (bar end) |
| **K8** | DnB core pattern: two-step · shuffle · rolling · jump-up · halftime · amen |
| **OCT − / +** | Keyboard octave |
| **TEMPO ±** | Coarse tempo (the panel's transport buttons) |
| **ARP / NOTE REPEAT / SCALE / CHORD** | Arpeggiate · repeat · diatonic snapping · full triads |
| **PITCH / MOD wheels** | Spring-back; exposed as `pitch`/`mod` for future mapping |
| **Wheels + LCD** | LCD shows style, chord, bpm and control values |

## Repository map

| Path | What |
|---|---|
| `ui/smk37.html` | The explorer: SMK-37 panel, Web Audio sequencer, eigenrhythm engine |
| `firmware/eigenrhythms.h` | Generated int8 banks for the AC791N firmware (6 styles × 6 axes) |
| `firmware/drum_kit.h` | GM-order one-shot kit table |
| `tools/eigenrhythms.py` | MIDI corpora → 16-step matrices → SVD → banks |
| `tools/export_eigenrhythms.py` | `banks.json` → `eigenrhythms.h` |
| `tools/build_kit.py` | MPC-SD one-shots → `kit/` + manifest + header |
| `model/` | `banks.json`, genre summaries, sample classification |
| `research/` | SMK37 eigenrhythm paper + notes |
| `docs/eigenrhythm-model.md` | The model, fader DOF, and PT-80 mechanics |

## Data & licenses

GMD (CC BY 4.0), E-GMD MIDI (CC BY 4.0), Groove2Groove (CC BY-NC), POP909 (research). Drums/keys/bass from MPC-SD. See `AGENTS.md` and `docs/eigenrhythm-model.md` for corpus URLs and per-genre bank provenance.