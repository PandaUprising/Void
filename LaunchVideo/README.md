# Void launch film — "Into the Void"

19.2 s · 1920 × 1080 · 60 fps · 100 BPM · stereo sound

https://github.com/user-attachments/assets/bea0a8c2-22d6-4782-875c-f0395d4ea9a7

[Download **Void-Launch.mp4**](Void-Launch.mp4)

![Void launch film, title shot](photos/hero.jpg)

"Into the Void" is a short launch film for Void. The black hole ring is the
centre of every shot; each cut changes only what goes into it. The click on
**Send to Void** starts one violet-to-cyan sweep that carries through the
clean, the feature cards and the end card.

This is a **drawn reconstruction** of Void.app, not a screen recording. Every
frame is drawn in code with Skia and every sound is synthesized in code.

## What is real and what is drawn

**Real**
- The app icon (`Icons/icon_1024.png`, copied to `assets/app_icon.png`).
- The product name, palette, layout and copy, rebuilt from the app sources:
  `Sources/Void/Design.swift` (palette, VoidOrb, backdrop), `SidebarView.swift`,
  `ScanView.swift`, `VoidRunView.swift` (the Void stage, chips, counter),
  `RunSheets.swift` (`UninstallPickerSheet`), `StatusView.swift`, and the tool
  names and descriptions in `Model.swift`.
- The flow: scan → select → Send to Void → live stage with real-item chips →
  per-tool features → dry run and safety.

**Drawn**
- All frames (UI, text, light, particles, black hole) are drawn by `film.py` on
  Skia, with the upstream kit `skia_kit.py`. No window of the running app was
  captured.
- Small vector glyphs stand in for SF Symbols. SF Pro text is rendered from
  the macOS system fonts (or from Apple's SF Pro download when `VOID_FONT_DIR`
  is set). Font files are not in this repo.

**Demo content (made up for the film)**
- All numbers, item names, app names, versions, processes, log rows and dates
  are demo data. The film's totals are consistent inside the story:
  8.6 GB and 4,218 items (sections: 4.8 + 1.4 + 2.4 GB; 2,431 + 1,204 + 583
  items; 6 optimizations), and the 24 chips in the stage sum to the same
  8,806 MB and 4,218 items. A real run will show different names and sizes.
- Status values (CPU, memory, storage, network, processes) are static demo
  values; only the bar wobble, the sparklines and the "Live" dot move.
- The History rows "Clean 8.6 GB · just now" and "Uninstall Xcode · 2 days ago"
  are demo entries.

**Shortened or simplified for 19.2 s**
- Window and card proportions are scaled up for 1080p. The Void stage fills a
  wide card instead of sitting inside the 980 pt window.
- The confirmation sheet and the password/Touch ID prompt are not shown. The
  app shows a confirmation sheet before a live run.
- The sidebar shows six of the eleven tools (Scan, Clean, Uninstall, Optimize,
  Analyze, Status). The real app lists all of them and scrolls.
- Uninstall picker: the sheet's Dry run toggle and confirmation text are left
  out. The film shows the selection list and puts the safety fact in the
  "Trash by default" card ("Uninstall moves app files to the Trash, so you
  can put them back.").
- The film has no accounts or live user data because Void has no accounts.

## Shots

100 BPM: one beat is 0.6 s, one bar is 2.4 s. The film is 8 bars (19.2 s) and
every cut lands on a beat. The cuts at 0.0, 2.4, 9.6, 12.0, 14.4 and 16.8 s are
bar lines; 6.0 s is the middle of bar 3. Every shot is one bar (2.4 s), except
Scan and The Void stage, which are 1.5 bars (3.6 s) each.

| Time (s) | Shot | On-screen copy | Events |
|---|---|---|---|
| 0.0–2.4 | Title | **Void** · "Deep clean your Mac." · "MACOS 15.4+ · APPLE SILICON" | Icon springs in on beat 1; two soft ring pulses spread from the icon at 0.92 s and 1.50 s; slow push-in |
| 2.4–6.0 | Scan start screen | "Scan first. A scan removes nothing." | Two soft glass sheens cross the window (2.84–3.56 s, 4.46–5.12 s); cursor glides in at 4.25 s; hovers and clicks **Send to Void** at 5.4 s; accent sweeps violet → cyan (0.9 s) |
| 6.0–9.6 | The Void stage | "Watch it go." | 24 chips spiral in and vanish; counter climbs 0 B → **8.6 GB**, 0 → **4,218 items**; 3 chips already in flight at the cut; run finishes at 9.0 s (ring pulse, header becomes "Sent to Void", **View History**) |
| 9.6–12.0 | Uninstall picker | "Whole apps, gone. Live stats, one click away." | Cursor glides in at 9.68 s and clicks the Xcode checkbox at 10.5 s; selection goes 1 → 2 apps; a soft glass sheen crosses the sheet (10.98–11.68 s) |
| 12.0–14.4 | Status | (same headline) | Hard cut on the 12.0 s downbeat (bar 6) to the live view; CPU bars and network lines move; a soft glass sheen crosses the card (12.86–13.52 s) |
| 14.4–16.8 | Dry run + safety | "Dry run everywhere. Nothing runs blind." | A soft glass sheen crosses the console card (14.66–15.32 s); cursor clicks **Run** at 15.6 s; `void clean --dry-run` prints 4,218 items · 8.6 GB and "Dry run finished — nothing was deleted." at 16.34 s |
| 16.8–19.2 | End card | **Void** · "Deep clean, uninstall, optimize." · "FOR MACOS · FREE AND OPEN SOURCE" · "A fork of Mole · GPL-3.0" | Bell arpeggio, kick and crash on the cut; orbit ring turns |

**The visual rule.** The black hole is the centre of every shot. The accent
palette (`accent(t)` in `film.py`) is the only light colour: the room glow, the
selected sidebar row, checkboxes, toggles, buttons, the ring tint and the
end-card orbit all read from it. The warm gold/orange gas of the disk stays
fixed artwork, as in the app's Void stage. After the 5.4 s click the accent is
cyan for the rest of the film.

## Sound

`score.py` writes `audio/score.wav` (48 kHz stereo float, 19.2 s, original and
sample-free, built with `sound_kit.py`):

- 100 BPM, D minor → F major, one chord per bar: Dm9 · Bbmaj7 · Fmaj9 ·
  Cadd9 · Dm9 · Bbmaj7 · Cadd9 · Fmaj9 (end card, 2.4 s).
- FM electric piano comping, warm pad, soft bass, brushed kit (kick, rim, hat,
  shaker), and a lead melody that enters in the second half at 10.2 s.
- Bell arpeggio + kick + crash on the final chord at 16.8 s.
- Foley: hover tick and click at 5.4 s, chime + swoosh for the colour sweep,
  soft "gulp" for each of the 24 chips (panned to where it vanished), chimes
  for the run finish at 9.0 s and the checkbox at 10.5 s, tick + swoosh on the
  Status cut at 12.0 s, tick and typing ticks with the dry-run lines
  (15.6–16.34 s), a swell into every cut.
- `audio/score.wav` is mastered to peak 0.89 and −14.7 dBFS RMS; `stage.finish`
  then sets the delivered mix to a −14.5 LUFS target with a measured two-pass
  normalization (measured on the final file: −14.7 LUFS).

## Checks on the final file

Measured on `Void-Launch.mp4`:

- ffprobe: 1920×1080, 60/1 fps, 1,152 frames, H.264 High yuv420p bt709,
  AAC-LC stereo 48 kHz, duration 19.200 s, 8,469,052 bytes (8.5 MB, about
  3.5 Mbit/s).
- `ebur128` on the final file: integrated −14.7 LUFS (the master target is
  −14.5 LUFS), true peak −2.3 dBFS, LRA 2.4 LU.
- `tempo.py --tail 1.2`: median changed area 1.4%; under 1% in 46.1% of
  comparisons and at least 8% in 9.6%. The longest quiet passages are
  9.6–11.1 s (1.5 s, mean 0.1%), 15.2–16.7 s (1.5 s, mean 0.7%) and
  3.4–4.6 s (1.2 s, mean 0.4%). None is longer than 2.5 s.
- Audio decoded from the final: head is not silent (0.0–0.1 s RMS −14.6 dBFS);
  tail fades to silence (19.1–19.2 s RMS −90 dBFS).
- Full decode with `ffmpeg -v error -i Void-Launch.mp4 -f null -`: no errors.
- 47 frames decoded from the final MP4 (5 contact sheets and 7 full-size
  stills) and viewed: colours, text fit, arrivals formed at every cut (not
  fading up from empty).

**Not checked:** nobody watched or listened to the film live in this
environment. Motion and sound were checked on stills, measurements and the
pace report only. The film was not made or tested on macOS; no Swift code was
changed for it. Please play it once.

## Rebuild

Requirements: Python 3.10+ with `numpy`, `scipy`, `skia-python`,
`uharfbuzz`, `opencv-python-headless`; FFmpeg with libx264; and the vendored
Cinetic Studio scripts under `tools/cinetic-studio/` (MIT).

```bash
python covers.py        # assets/app_icon.png, assets/backdrop_icon.png
python score.py         # audio/score.wav
python film.py photos   # photos/*.jpg (hero with copy; features without copy/cursor)
python film.py render   # out/picture.mp4 (H.264 CRF 15, 60 fps, bt709)
python film.py final    # Void-Launch.mp4 (mixes audio/score.wav, -14.5 LUFS)
python film.py still 8.0 12.3      # debug JPG stills in out/
python film.py sheet 0.0 2.4 6.0   # labelled contact sheet in out/
```

- **Fonts.** On macOS the film uses `/System/Library/Fonts/SFNS.ttf` and
  `SFNSRounded.ttf`. On other systems set `VOID_FONT_DIR` to a folder that
  holds Apple's SF Pro static OTFs (`SF-Pro-Display-*.otf`,
  `SF-Pro-Rounded-*.otf`, for example from Apple's SF Pro download). Font
  files are not redistributed in this repo.
- **Environment used for this cut.** Linux x86-64, Python 3.12, FFmpeg 7.0.2
  static, `skia-python` 144.1, `VOID_FONT_DIR` pointing to SF Pro OTFs.
- `out/parts/` is a resumable render cache and is not committed. `audio/` and
  `out/` are created by the scripts.

## Stills for the README

Hero (with copy):

![Hero](photos/hero.jpg)

Feature photos (editorial copy and cursor hidden through `SILENT_COPY` and
`HIDE_CURSOR` in `film.py`):

| | |
|---|---|
| ![Scan](photos/feature-scan.jpg) | ![Void stage](photos/feature-void.jpg) |
| ![Uninstall picker](photos/feature-uninstall.jpg) | ![Status](photos/feature-status.jpg) |
| ![Dry run](photos/feature-dry-run.jpg) | |

## Folder layout

```
LaunchVideo/
  Void-Launch.mp4        final cut (19.2 s, with sound)
  film.py                scene, shots, UI drawing, photos, render and final commands
  covers.py              artwork generated from the real app icon
  score.py               original score and foley -> audio/score.wav
  skia_kit.py            Skia drawing helpers (launch-film kit; static-font fallback added)
  sound_kit.py           synth instruments and master (launch-film kit)
  film_skeleton.py       kit reference skeleton (unchanged)
  assets/                app_icon.png, backdrop_icon.png
  photos/                hero.jpg + 5 feature stills
  tools/cinetic-studio/  stage.py, tempo.py, review.py, study.py, LICENSE.txt (MIT)
  README.md
```

## Credits and licence

- **Cinetic Studio v3** (MIT) — `tools/cinetic-studio/` provides the H.264
  encoder/mixer (`stage.py`), the pace check (`tempo.py`), the review helpers
  and `LICENSE.txt`. https://github.com/Leonxlnx/cinetic
- **SF Pro** is Apple's typeface. Rendering with it locally is fine; the font
  files are not shipped here.
- **Void** is a fork of Mole and is licensed GPL-3.0. The icon and UI design
  belong to the Void project.
- The drawings, the edit and the score were made for this film.
