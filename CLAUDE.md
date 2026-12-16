# 拍好就剪 — project notes for Claude Code

Owner: Ken Voon (GitHub `KenVoon3666`). Talks to Claude mostly in Chinese; reply in the language he writes in.

## What it is
A phone web app (PWA) that turns photos and video clips into a finished short video:
upload → (optional AI) analysis and story → storyboard review → in-browser render → download / share.
Two modes: **做生意** (shop promos: car, fashion, food, beauty, home, fitness, pet, other) and **生活分享** (travel, food, daily, party, family, hobbies).
Target users include elderly people, so every flow must stay step-by-step, big buttons, plain words.

Live site: https://kenvoon3666.github.io/paihaojiujian/ (GitHub Pages from the repo root, branch `main`).
Ken installs it on his Android phone from Chrome ("Add to Home screen"). Pushing to `main` updates his phone after he fully closes and reopens the app.

## First-time setup of this folder (do once)
This folder was copied from the cloud session and is **not yet a git repo**. Connect it to GitHub without losing anything:
```
git init -b main
git remote add origin https://github.com/KenVoon3666/paihaojiujian.git
git fetch origin
git reset --soft origin/main     # keeps these files, adopts GitHub history
git add -A && git commit -m "Add project notes, tests and docs"
git push -u origin main
```
`extras/` and `dev/tests/output/` are git-ignored (big files, backups).

## Files
- `index.html` — the whole app (HTML + CSS + JS, ~1200 lines). All code is inside one `<script>{ ... }</script>` block.
- `sw.js` — service worker, network-first, cache `phj-v1`. `manifest.webmanifest`, `icon-*.png` — PWA install.
- `dev/tests/` — Playwright tests (see its README). `dev/i18n/translations.json` — read-only export of the UI translation table.
- `docs/` — selling points, roadmap.
- `extras/` — tutorial videos, old backups, and the older Claude-artifact version (uses Claude's built-in AI instead of Gemini). Not deployed.

## Architecture (index.html)
- **No build step, no dependencies.** Plain JS, canvas 2D, Web Audio, MediaRecorder. Keep it that way unless there's a strong reason.
- Code sits in a block scope, so `const`s aren't global. Function declarations are, via sloppy-mode hoisting. Test hooks: `__S()` returns state `S`; `__X()` returns `{STY}`.
- **State:** `S` (view, draft, proj, work). Projects are stored in IndexedDB `phj`, store `w`, through `dbPut(clean(p))`. Settings live in localStorage: `phj-ui` (UI language), `phj-ai` (provider and keys), `phj-gmodel`, `phj-brand`, `phj-ind`.
- **Wizard** (`#vNew`): 4 steps (`wzGo`, `wzCheck`): 1 media, 2 category (`IND`, search `findOpts`), 3 text (place/date/description, templates), 4 style (`STY` editing styles, `LOOKS` colour, `#arA` size, `#slA` subtitle language, more settings `ROWS`).
- **Analysis** (`prep` → `anImg` / `anVid`; `analyzeSet`): dHash + colour signature for duplicates (`skip`, `dupOf`), Laplacian sharpness (`shp`), luma/contrast, quality `q`, `lowq` blur flag. Video: picks the busiest 3 s window (`ss`).
- **Plan:** `makePlan` (AI, prompt = `ctx` + `mediaList` + `rules` + `rulesStory` + `rulesL2` + `FMT`) → `fixPlan` → `postPlan`. Without AI: `fallbackPlan` (chronological, hero opening, highlight at ~70 %, chapters by time gaps, trilingual sentence pools `TRI` / `POOL` / `POOLX`). Segments: `{m, role, sec, ss, narration, subtitle, subtitle2, keywords, vid}`.
- **Storyboard:** `build(p, first)` stops after the plan when `set.board` is on and opens `openRes` in board mode (no video yet). The `#applyB` dock says "看起来可以，生成视频". `apply()` → `build(p, false)` renders.
- **Render** (`render`): sizes `ARS` (9:16, 16:9, 1:1), `W` and `H` set per render. `RS` render scale: 4K tries `RS=2` and benchmarks, falling back to 1080p (`down4k`), or to 720p on slow devices. `bake()` pre-grades photos (GRADE filter + SVG sharpen `#shp1` / `#shp2`), LRU of 4. `frame(t)` draws media, transitions (`STY[..].tr`: fade, dip, slide, zoom, wipe, flash, cut), fx, subtitles (bilingual second line), title, watermark, end card. `timeline()` applies style pace and beat quantisation.
- **Project ratio and fitting:** the ratio belongs to the project (`set.ar`); clips never change it. Each clip is fitted to the project canvas in `media()` by `set.frame`: `fill` 智能 (legacy, cover unless very different), `crop` (always cover), `blur` (whole clip + blurred background), `fit` (whole clip + black), `card` (photo frame). In `blur` and `fit` the photo zoom never crops (scale ≤ 1). The `#arTag` / `#arTag2` badge shows the ratio; changing it after media was added shows a toast (`AR_W`).
- **Media checks:** `prep()` checks every file before use: readable, decodes within a time limit, real size from the decoder (not the file name). `mp4Info()` reads MP4/MOV rotation and codec. If the browser ignores rotation, `m.rotFix` and `rotSnap()` turn the frames upright. A problem file is kept in the list with `m.err` (a key of `MERR`), shown red with its name, the reason and 换一个 / 移除 buttons. `build()` runs `checkMedia()` first; a failure opens `#mediaErrOv` (移除它们，继续生成 → `dropMedia()`, or go back). It never spins forever.
- **People protection:** `findPeople()` runs on the 640 px picture when a file is added: the browser `FaceDetector` if there is one, else `skinBoxes()` (skin-colour patches; errs on the safe side). With AI, `detectPeople()` in `build()` asks for face + person boxes (and plates when blurring), one call per 6 pictures; it replaces the old blur-only pass. Saved as `m.ppl = {s, b:[{x,y,w,h,t}]}`. In `render`, `protOf()` turns faces into head + shoulders areas. `safeCover()` keeps them inside the crop window by shrinking zoom and pan; if they cannot fit, `fitDraw()` shows the whole picture (blurred or black background). `curFR` holds the current scene's face rectangles; `subtitle()`, `title()` (`ttY`) and `mark()` move away from them.
- **Creation modes (`p.cmode`, saved with the project):** `'ai'` (default) or `'self'`. `FLOW` lists the wizard steps per mode:
  - ai: mode, media, kind, words, fin
  - self: mode, media, kind, style, words, deco, fin

  Sections use `data-st="<key>"`. `wzGo()` takes a step key or a 1-based index into the current flow; `wzKey()` returns the current key. AI mode turns `set.board` off (no storyboard). Both modes use the same engines. Old drafts with no `cmode` open as `'self'`. The confirm step (`fin`) holds ratio, music (`setsHTML(set, ['music'])`), subtitle language and the remaining settings.
- **Stickers and personal captions (`m.dec = {st:[{e,x,y,s,r}], cap}`, saved per media item):**
  - x and y are the sticker centre as a fraction of the photo; s is the size as a fraction of the photo's shorter side; r is the angle in radians.
  - `stkCanvas(e)` draws a sticker once (emoji, or a comic starburst for text) and is shared by the editor and the renderer.
  - In `render()`, `decoDraw()` runs inside each media draw (`safeCover` / `fitDraw` / legacy / `cardDraw`). It uses the photo's own coordinates, so decorations move with zoom, pan, transitions and flying cards, and never show on other scenes. `DL` is the time inside the scene (delayed 2.2 s on the title scene).
  - Stickers are kept off faces three times: `nudge()` when dropped in the editor, the search inside `decoDraw`, and skipping when there is no room.
  - A captioned scene hides the AI subtitle.
  - `analyzeSet` never skips decorated photos. `postPlan` adds them back if the plan left them out.
  - The editor (`#decoEd`) lives in the self-mode `deco` step. For AI mode (confirm page) and the result page it is moved into `#decoOv`.
  - Help: `help('stk'|'cap'|'ar')`.
- **Card mode (白边相框):** one card per scene. The previous card flies out during the first 0.45 s (`cardDraw(..., o)`), so photos never pile up.
- **Render safety:** video elements open lazily (`vOpen` / `vClose`, at most the current segment ±2), so a phone never decodes many videos at once. Loading, fonts, audio decode, logo and cover all have time limits (`withT`). A video that is not ready shows its thumbnail; the names are listed afterwards (`r.miss`). `dbPut` / `dbDel` handle `onabort` and time out, so a full phone no longer hangs the 生成视频 button.
- **Music library:** `music/engine.js` (global `PHJMusic`: `render(track,len)` → AudioBuffer via OfflineAudioContext, `compose`, `natural`, `speech(buffer)` speech finder) + `music/library.json` (built by `dev/music/build_library.py`: 12 cats, 51 tracks, 3-language names/moods, licence records). Only `src:'gen'` tracks are playable today. In index.html: `mlib()` loads the library (`MLIB`, read in tests via `__M().L`), `trackOf(p)` resolves `set.mstyle` ('auto' | track id | 'mine' | old style names via `MLEG`), `mRec(p)` recommends (AI `plan.music` first, then style/kind/keywords), `mBpm(p)` drives beat sync, `mRender` caches rendered buffers, `mPlay` previews, `#musOv` picker (`rMus`, `mPick`). `set.mpick` = user chose a track (applySty/indDefaults then leave it). `set.mvol` (default 70) / `set.ovol` (default 100, squared). If the library or engine fails, the old `music()` synth (`MST`) is used.
- **Audio mix in `render()`:** music → `duck` → `vduck` → master; videos' own sound → `obus` → master. `mSpeech(m)` decodes each video's sound once and stores `m.sp` ({v:1,r:[[t0,t1]]} | {fail,na}); music ducks to 0.3 only inside speech, 0.6 if the sound could not be read, not at all without a sound track (`hasAud`). Narration: `nGain` loudness, ducks music and `obus`. User songs get beat detection (`analyzeSong`).
- **AI providers:** Gemini by default (`gemPick` lists the models the key can use, with timeouts via `tmo`). Also OpenAI-compatible, Claude, Doubao. All calls go from the phone with the user's own key. There is no backend, by Ken's choice. Never put a key in the code.
- **i18n:** `UI_DICT` (Chinese string → [en, ms]) and `UI_PAT` regex rules. A MutationObserver translates the DOM when `phj-ui` is en or ms. Mark user content `data-notr`. **Every new Chinese UI string needs a dict entry**, or it shows in Chinese. Check with `dev/tests/ui_translation.py`. The app name 拍好就剪 is never translated.

## Rules Ken has set
- AI is optional; the app must make a good video without it.
- Users bring their own AI (Gemini first, simplest path). No shared account or backend.
- Elderly-friendly: numbered steps, the next step only when the current one is done, plain words.
- Whole UI in 中文 / English / Bahasa Melayu; bilingual subtitles (中+英, 英+马, 中+马).
- Don't rename the app.

## Testing
Test every change with the Playwright scripts before pushing (see `dev/tests/README.md`). For anything about media, ratio or rendering also run `mixed_ratio.py`, `photo_layout.py` and `people_protect.py` (real renders of mixed shapes, rotation, broken files, full storage; exits 1 on failure; test files come from `make_mixed_media.py`). Headless Chromium renders in real time, so a video test takes 15–30 s. A slow machine drops to 720p; that's expected.
Known limitations: browser TTS can't be recorded into the file; true AI upscaling isn't feasible on-device; 4K depends on the phone.
