"""Original score and foley for the Void launch film ("Into the Void").

100 BPM, D minor -> F major cadence: Dm9 - Bbmaj7 - Fmaj9 - Cadd9 - Dm9 -
Bbmaj7 - Cadd9 - Fmaj9 (end card). Everything is synthesized with sound_kit:
FM electric piano comping, warm pad, soft bass, brushed kit, a lead melody in
the second half, bell arpeggio + kick + crash on the final chord, plus foley
for the press, the colour sweep, the checkbox, the Run click, the dry-run
output and one soft "gulp" for each chip that falls into the void.

Run:  python score.py      -> audio/score.wav (48 kHz stereo, 19.2 s)
"""
import random
from math import cos, sin, pi
from pathlib import Path

import numpy as np

import sound_kit as S
from sound_kit import SR, add, add_st, hz

HERE = Path(__file__).resolve().parent
SECONDS = 19.2
N = int(round(SECONDS * SR))
BEAT, BAR = 0.6, 2.4

T_PRESS = 5.4
T_SWEEP = 5.4
T_DONE = 9.0
T_UNINSTALL = 10.5
T_STATUS = 12.0
T_RUN = 15.6
T_END = 16.8

music = np.zeros((2, N))
send = np.zeros((2, N))
fx = np.zeros((2, N))

S.rng = np.random.default_rng(23)

# ------------------------------------------------------------------ demo data: chip vanish times (must match film.py)

def _chip_schedule():
    rnd = random.Random(11)
    n = 24
    vanish = [6.80, 7.04, 7.26]
    rest = n - 3
    for k in range(rest):
        vanish.append(7.66 + (8.84 - 7.66) * (k + rnd.uniform(0.15, 0.85)) / rest)
    vanish.sort()
    out = []
    for i, vt in enumerate(vanish):
        if i < 3:                                   # fixed flight, as in film.py
            life = vt - (5.30, 5.48, 5.66)[i]
            angle = (0.10, pi * 1.10, pi * 1.90)[i]
            spin = (0.50, -0.45, 0.48)[i]
            _r0 = (560, 640, 600)[i]
        else:
            life = rnd.uniform(1.12, 1.55)
            if i % 4 == 0:
                angle = rnd.choice((rnd.uniform(-0.10, 0.10), rnd.uniform(pi - 0.10, pi + 0.10)))
            else:
                angle = rnd.uniform(pi * 1.05, pi * 1.95)
            spin = rnd.uniform(0.42, 0.80) * rnd.choice((-1, 1))
            _r0 = rnd.uniform(520, 740)
        end_angle = angle + spin * life * (0.4 + 0.85)
        out.append((vt, cos(end_angle)))
    return out


# ------------------------------------------------------------------ harmony

CHORDS = [
    # start, length, name, pad notes (MIDI), bass root
    (0.0, 2.4, "Dm9", [50, 53, 57, 60, 64], 38),
    (2.4, 2.4, "Bbmaj7", [46, 50, 53, 57, 60], 34),
    (4.8, 2.4, "Fmaj9", [41, 45, 48, 52, 55], 41),
    (7.2, 2.4, "Cadd9", [48, 52, 55, 57, 62], 36),
    (9.6, 2.4, "Dm9", [50, 53, 57, 60, 64], 38),
    (12.0, 2.4, "Bbmaj7", [46, 50, 53, 57, 60], 34),
    (14.4, 2.4, "Cadd9", [48, 52, 55, 57, 62], 36),
    (16.8, 2.4, "Fmaj9", [41, 45, 48, 52, 55], 41),
]

# Pads: warm bed, slow attack, a little wider than the beat
for start, length, name, notes, root in CHORDS:
    t0 = max(0.0, start - 0.05)
    dur = length + (0.55 if start < T_END else 0.5)
    pair = S.pad([hz(m) for m in notes], dur)
    add_st(music, t0, pair, 0.112)
    add_st(send, t0, pair, 0.068)

# Electric piano comping on the 8th-note grid
EP_PATTERN = [(0.0, 0.85), (0.9, 0.55), (1.2, 0.70), (1.8, 0.60), (2.1, 0.48)]
for bi, (start, length, name, notes, root) in enumerate(CHORDS):
    voicing = [m + 12 for m in notes[1:4]]
    if start >= T_END:
        # final chord: one rolled voicing, then air
        for k, m in enumerate([notes[0] + 24, notes[1] + 24, notes[2] + 24, notes[3] + 24]):
            sig = S.ep(hz(m), dur=2.2, bright=0.75, decay=0.8)
            add(music, start + 0.03 * k, sig, 0.060, pan=(-0.25 + 0.17 * k))
            add(send, start + 0.03 * k, sig, 0.040, pan=(-0.25 + 0.17 * k))
        continue
    for off, vel in EP_PATTERN:
        t0 = start + off
        if t0 >= T_END:
            continue
        for k, m in enumerate(voicing):
            sig = S.ep(hz(m), dur=1.0, bright=0.70 + 0.15 * vel, decay=0.38)
            pan = -0.22 + 0.22 * k
            add(music, t0 + 0.008 * k, sig, 0.044 * vel, pan=pan)
            add(send, t0 + 0.008 * k, sig, 0.030 * vel, pan=pan)

# Soft bass
BASS_PATTERN = [(0.0, 0.56, 1.0), (0.9, 0.26, 0.62), (1.2, 0.50, 0.82), (1.8, 0.26, 0.58)]
for start, length, name, notes, root in CHORDS:
    if start >= T_END:
        add(music, start, S.bass(hz(root), dur=1.6, drive=1.05), 0.30)
        continue
    for off, dur, vel in BASS_PATTERN:
        t0 = start + off
        if t0 >= T_END - 0.05:
            continue
        add(music, t0, S.bass(hz(root), dur=min(dur, T_END - t0), drive=1.2), 0.29 * vel)

# Brushed kit: 100 BPM, kick on 1 and 3, rim on 2 and 4
for k in range(0, int(round(T_END / 0.3))):   # 8th-note grid, 0.0 .. 16.5
    t8 = k * 0.3
    if t8 >= T_END - 0.01:
        break
    in_bar = k % 8
    bar_i = k // 8
    if in_bar == 0:
        add(music, t8, S.kick(1.0), 0.44)
    elif in_bar == 2:
        add(music, t8, S.rim(0.88), 0.27)
    elif in_bar == 4:
        add(music, t8, S.kick(0.82), 0.36)
    elif in_bar == 6:
        add(music, t8, S.rim(0.92), 0.28)
    elif in_bar == 7 and 0 < bar_i < 6:
        add(music, t8, S.kick(0.38), 0.17)
    hp = (0.58, 0.32, 0.55, 0.34, 0.58, 0.32, 0.58, 0.38)[in_bar]
    add(music, t8, S.hat(hp), 0.145, pan=0.18 if in_bar % 2 else -0.12)
for k in range(0, int(round(T_END / 0.15))):  # 16th shaker, 0.0 .. 16.65
    t16 = k * 0.15
    if t16 >= T_END - 0.01:
        break
    add(music, t16, S.shaker(0.36 if k % 2 == 0 else 0.20), 0.115, pan=0.32)

# Final chord is on the end card: kick, crash, bell arpeggio, soft pulse
add(music, T_END, S.kick(1.0), 0.48)
add(music, T_END, S.crash(0.85, dur=2.2), 0.40)
add(music, T_END + 1.2, S.kick(0.45), 0.20)
add(music, T_END + 0.6, S.rim(0.45), 0.12)
BELL_NOTES = [(0.00, 77, 0.17), (0.15, 81, 0.15), (0.30, 84, 0.14), (0.45, 88, 0.12), (0.60, 84, 0.10), (0.90, 93, 0.075)]
for off, midi, g in BELL_NOTES:
    sig = S.bell(hz(midi), dur=2.2, shimmer=0.9)
    add(music, T_END + off, sig, g, pan=-0.3 + 0.12 * BELL_NOTES.index((off, midi, g)))
    add(send, T_END + off, sig, g * 0.95, pan=0.0)

# Lead melody: enters in the second half (bar 5)
LEAD = [
    (10.20, 69, 0.70, 0.85), (10.80, 72, 0.55, 0.75), (11.25, 74, 0.90, 0.90), (11.85, 76, 0.55, 0.75),
    (12.30, 74, 0.75, 0.85), (12.90, 77, 0.60, 0.80), (13.50, 76, 0.55, 0.72), (14.10, 74, 0.55, 0.70),
    (14.70, 72, 0.50, 0.68), (15.15, 74, 0.45, 0.68), (15.60, 76, 0.55, 0.72), (16.20, 79, 0.45, 0.72),
]
for t0, midi, dur, vel in LEAD:
    sig = S.lead(hz(midi), dur=dur)
    add(music, t0, sig, 0.082 * vel, pan=0.10)
    add(send, t0, sig, 0.060 * vel, pan=0.0)

# ------------------------------------------------------------------ foley and transitions

def gulp():
    n = int(0.17 * SR)
    t = np.arange(n) / SR
    f = 520 * np.exp(-t / 0.065) + 140
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 0.055) * np.minimum(1, t / 0.006)
    nz = S.bp(S.rng.standard_normal(n), 300, 1800, 1) * np.exp(-t / 0.04) * 0.22
    return S.fade_tail(x + nz, 0.04)


# one soft gulp per chip that falls in, panned to where it vanished
for vt, pan in _chip_schedule():
    add(fx, vt - 0.02, gulp(), 0.085, pan=0.55 * pan)

# swells into every cut (start 0.55-0.7 s before and land on the cut)
for cut, dur, g in ((2.4, 0.55, 0.115), (6.0, 0.55, 0.14), (9.6, 0.55, 0.12), (12.0, 0.55, 0.10),
                    (14.4, 0.55, 0.115), (16.8, 0.70, 0.13)):
    add(fx, cut - dur, S.swell(dur, peak=1.0), g)
# opening air at 0.0 is the kick + pad; add a soft reverse-style tail under bar 1
add(fx, 1.85, S.swell(0.55), 0.07)

# press + colour sweep at 5.4 s: tick, chime and swoosh
add(fx, 5.06, S.tick(3200, bright=0.7), 0.10)          # hover tick
add(fx, T_PRESS, S.tick(2600, body=620), 0.34)          # click
add(fx, T_PRESS, S.swoosh(0.95, 5600, 420), 0.17)       # violet -> cyan sweep
bell_a = S.bell(hz(81), dur=1.9, shimmer=1.0)
add(music, T_PRESS, bell_a, 0.125)
add(send, T_PRESS, bell_a, 0.12)
bell_b = S.bell(hz(88), dur=1.6, shimmer=0.8)
add(send, T_PRESS + 0.06, bell_b, 0.075)

# run finished pulse at 9.0 s
add(music, T_DONE, S.bell(hz(84), dur=1.5, shimmer=0.8), 0.085)
add(send, T_DONE, S.bell(hz(84), dur=1.5, shimmer=0.8), 0.085)

# Uninstall checkbox at 10.5 s
add(fx, T_UNINSTALL, S.tick(2900, body=660), 0.30)
add(send, T_UNINSTALL, S.bell(hz(86), dur=0.9, shimmer=0.6), 0.055)

# Status swap at 12.0 s
add(fx, T_STATUS, S.tick(3400, body=760, bright=0.8), 0.14)
add(fx, 11.88, S.swoosh(0.30, 6000, 1200), 0.075)

# Run click at 15.6 s and the dry-run output lines
add(fx, 15.42, S.tick(3200, bright=0.7), 0.10)
add(fx, T_RUN, S.tick(2600, body=620), 0.32)
for tl, g, fr in ((15.70, 0.085, 3000), (15.86, 0.060, 3300), (16.02, 0.060, 3500), (16.18, 0.075, 3200)):
    add(fx, tl, S.tick(fr, dur=0.045, bright=0.6), g)
chk = S.bell(hz(88), dur=1.2, shimmer=0.9)
add(fx, 16.34, S.tick(3900, body=880, bright=0.7), 0.10)
add(music, 16.34, chk, 0.075)
add(send, 16.34, chk, 0.085)

# ------------------------------------------------------------------ master

out = HERE / "audio" / "score.wav"
print("chords:", " ".join(c[2] for c in CHORDS))
mix = S.master(music, send, fx, str(out), fade_out=1.6, peak=0.89, drive=1.10)
print("wrote", out)
