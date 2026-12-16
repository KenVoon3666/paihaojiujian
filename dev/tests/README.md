# Tests

Setup (once):
```
pip install playwright
playwright install chromium
```

Run from anywhere; each script finds the app at `../../index.html` and writes screenshots and videos to `dev/tests/output/`.

| Script | What it checks | Args |
|---|---|---|
| `e2e.py` | Full journey ("我想自己创作" mode), life mode: upload test media → analysis → storyboard → reorder → render → download | `UI STYLE SIZE SUBS`, e.g. `zh travel 916 zh+en` |
| `e2e_biz.py` | Same in business mode, asks for 4K (expects a fallback on slow machines) | e.g. `ms product 11 ms` |
| `e2e_ai.py` | AI path with a simulated Gemini reply that uses a duplicate photo (must be removed) | e.g. `zh travel 916 zh` |
| `e2e_reedit.py` | Storyboard off → render → edit a caption → re-render → undo → reopen from home | — |
| `styles.py` | Pacing of all 9 styles and mid-transition frames for 4 | — |
| `ai_connect.py` | Gemini connect: good key, bad key, no answer (20 s timeout) | — |
| `ui_translation.py` | No leftover Chinese in the English UI (allowed: 拍好就剪, 中文, 中+EN, 中+BM) | — |
| `wide_layout.py` | Desktop width, no horizontal scroll | — |
| `clip_analysis.py` | Video clip start picks the moving part (expects `ss` ≈ 4) | — |
| `mixed_ratio.py` | Mixed shapes in one project, really rendered and decoded: 9:16+16:9, square, photos+videos, rotation metadata, mixed resolutions, all 5 fit modes, 8 videos at once, broken file, file gone at generate, full storage, ratio badge and warning. Checks size, not black, right way up, video moving. **Exits 1 on failure.** | optional case name filter, e.g. `rotation` |
| `creation_modes.py` | The two creation modes, driven by taps only: mode cards, AI flow (5 steps, no storyboard, real MP4), self flow (6 steps, storyboard, real MP4), Back/Next keep input, mode saved in IndexedDB, draft reopens in its mode, phone-width screenshots `output/mode_*.png`. **Exits 1 on failure.** | — |
| `stickers.py` | Per-photo stickers and captions. Editor driven by taps and drags: add, drag onto a face (must be moved off), corner handle, smaller/bigger/turn/replace/delete, caption, help, saved + reopen, AI-mode entry, English screen. Real MP4s in 9:16, 16:9 and 1:1 card: each sticker only on its own photo, faces never covered, caption shown and the AI subtitle hidden there. Adding from the result page and remaking. Duplicates and plans keep decorated photos. **Exits 1 on failure.** | `output/stickers_*.png` |
| `photo_layout.py` | Photos never pile up or overlap: 6 coloured photos, every frame mode × ratio × style, checks that only the current photo is visible mid-scene and near the end. Saves contact sheets `output/layout_*.png`. **Exits 1 on failure.** | optional name filter |
| `people_protect.py` | Faces are never cut off or covered: test people carry 4 cyan dots on the face, all must stay visible at 5 moments per scene. Edge person, wide group, captions, title, watermark, card mode, AI boxes. `PHJ_ROOT=<folder>` runs it against another copy of the app. **Exits 1 on failure.** | optional name filter |
| `music_library.py` | Music library: 12 categories / 51 tracks with metadata and licence; every track renders cleanly with intro, melody, development, variation, ending; 180 s without exact repeats; same-category tracks differ; picker on a phone (recommendations, categories, filters, ▶/⏸, ✓, English); real MP4s: fade-in/out, sync with the composed track, cuts on the beat, piano vs electronic, 30 s video; AI music picks (faked AI). **Exits 1 on failure.** | `a` `b` `c` `d` to run one part |
| `audio_mix.py` | Speech-aware ducking, volumes, narration and own-song fade in real MP4s. Measures the music alone below 100 Hz (test sounds are above 160 Hz) against a music-only copy of the same video. **Exits 1 on failure.** | `a` (speech finder) `b` (videos) |
| `make_speech_media.py` | Makes `media/speech/` (talking, street noise, silent video, narration) with macOS `say` + ffmpeg; `audio_mix.py` runs it if missing | — |
| `make_mixed_media.py` | Makes the test files for `mixed_ratio.py` in `media/mixed/` (already there; rerun only if lost) | — |

`media/` has the test set: `a2_dup.jpg` is a near-duplicate of `a1.jpg`, `c_blur.jpg` is blurred, and `v1.webm` has movement between 3 and 6 s.
`media/mixed/` has clips and photos of every shape, each with a red bar on top and a blue bar on the left so a test can see which way up they were drawn. `v_rot90.mp4` is stored landscape with a 90° rotation flag, `p_exif6.jpg` uses EXIF rotation, `broken.mp4` is random bytes.

Quick full check: `./run_all.sh`
