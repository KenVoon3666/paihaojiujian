# Tests

Setup (once):
```
pip install playwright
playwright install chromium
```

Run from anywhere; each script finds the app at `../../index.html` and writes screenshots and videos to `dev/tests/output/`.

| Script | What it checks | Args |
|---|---|---|
| `e2e.py` | Full journey, life mode: upload test media → analysis → storyboard → reorder → render → download | `UI STYLE SIZE SUBS`, e.g. `zh travel 916 zh+en` |
| `e2e_biz.py` | Same in business mode, asks for 4K (expects a fallback on slow machines) | e.g. `ms product 11 ms` |
| `e2e_ai.py` | AI path with a simulated Gemini reply that uses a duplicate photo (must be removed) | e.g. `zh travel 916 zh` |
| `e2e_reedit.py` | Storyboard off → render → edit a caption → re-render → undo → reopen from home | — |
| `styles.py` | Pacing of all 9 styles and mid-transition frames for 4 | — |
| `ai_connect.py` | Gemini connect: good key, bad key, no answer (20 s timeout) | — |
| `ui_translation.py` | No leftover Chinese in the English UI (allowed: 拍好就剪, 中文, 中+EN, 中+BM) | — |
| `wide_layout.py` | Desktop width, no horizontal scroll | — |
| `clip_analysis.py` | Video clip start picks the moving part (expects `ss` ≈ 4) | — |

`media/` has the test set: `a2_dup.jpg` is a near-duplicate of `a1.jpg`, `c_blur.jpg` is blurred, and `v1.webm` has movement between 3 and 6 s.
Quick full check: `./run_all.sh`
