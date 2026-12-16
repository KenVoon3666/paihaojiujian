/* 拍好就剪 — original music engine.
 *
 * Every track in music/library.json with "src":"gen" is composed here, note by note, from its recipe:
 * key, scale, chord progressions, song form, melody feel, instruments, drum pattern.
 * Nothing is sampled or recorded: instruments are synthesised (additive / FM / Karplus–Strong plucked
 * string / filtered noise), so the app owns every sound it makes.
 *
 *   PHJMusic.render(track, seconds, opts) -> Promise<AudioBuffer>   (OfflineAudioContext, faster than real time)
 *   PHJMusic.compose(track, seconds)      -> {ev, secs, bar, ...}     (pure data, used by tests)
 *   PHJMusic.natural(track)               -> length in seconds of one full pass of the song form
 *   PHJMusic.speech(audioBuffer)          -> [[t0,t1],...] seconds that sound like people talking
 *
 * Structure of every piece: intro -> main melody (A) -> development (B) -> emotional or rhythmic
 * variation (C: climax or breakdown) -> returns with variations (ornaments, octave, harmony, new
 * instrument, key lift on long pieces) -> outro -> final chord that rings out. Longer videos get more
 * sections with new variations instead of a loop.
 */
(function () {
'use strict';
const SR = 44100;

/* ---------- helpers ---------- */
function rng(seed) { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function hash(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
const mtof = m => 440 * Math.pow(2, (m - 69) / 12);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const pick = (r, a) => a[Math.floor(r() * a.length) % a.length];

const KEYS = { C: 60, 'C#': 61, Db: 61, D: 62, 'D#': 63, Eb: 63, E: 64, F: 65, 'F#': 66, Gb: 66, G: 67, 'G#': 68, Ab: 56, A: 57, 'A#': 58, Bb: 58, B: 59 };
const SCALES = { maj: [0, 2, 4, 5, 7, 9, 11], min: [0, 2, 3, 5, 7, 8, 10], dor: [0, 2, 3, 5, 7, 9, 10], mix: [0, 2, 4, 5, 7, 9, 10], lyd: [0, 2, 4, 6, 7, 9, 11], hmin: [0, 2, 3, 5, 7, 8, 11], phr: [0, 1, 3, 5, 7, 8, 10] };
// which of the 7 scale steps a melody may use (pentatonic / Japanese colours)
const MELS = { all: [0, 1, 2, 3, 4, 5, 6], penta: [0, 1, 2, 4, 5], pmin: [0, 2, 3, 4, 6], miyako: [0, 1, 3, 4, 5] };

const CELLS = {
  4: {
    ballad: [[2, 1, 1], [1.5, .5, 2], [1, 1, 2], [3, 1], [1, .5, .5, 2], [2, 2], [1, 1, 1, 1]],
    pop: [[1, 1, .5, .5, 1], [.5, .5, 1, 1, 1], [1.5, .5, 1, 1], [1, .5, .5, .5, .5, 1], [.5, 1, .5, 2], [1, 1, 1, .5, .5]],
    dance: [[.5, .5, .5, .5, 1, 1], [.75, .75, .5, 1, 1], [.5, 1, .5, 1, 1], [1, .5, .5, 1, 1], [.75, .75, .5, .5, .5, 1]],
    slow: [[4], [2, 2], [3, 1], [2, 1, 1], [1, 3]],
    lilt: [[1.5, .5, 1.5, .5], [1, .5, .5, 1, 1], [.5, .5, 1, .5, .5, 1], [1.5, .5, 2]],
    swing: [[1, .5, .5, 1, 1], [.5, .5, .5, .5, 2], [1.5, .5, 2], [.5, 1, .5, 2], [1, 1, .5, .5, 1]],
  },
  3: { waltz: [[2, 1], [1, 1, 1], [1.5, .5, 1], [3], [1, .5, .5, 1]], ballad: [[2, 1], [1, 2], [3], [1.5, .5, 1]] },
};
const CAD = { 4: [[1, 1, 2], [2, 2], [1.5, .5, 2], [4], [1, 3]], 3: [[1, 2], [3], [2, 1]] };
const DEFLAY = { pad: 0, comp: .2, bass: .3, arp: .6, drum: .5, perc: .35, lead2: .85, dbl: .92, tex: 0 };

/* ---------- harmony ---------- */
function tonal(T) {
  const sc = SCALES[T.sc] || SCALES.maj, root = (KEYS[T.key] != null ? KEYS[T.key] : 60);
  const mel = MELS[T.mel] || MELS.all;
  const d2m = d => { const n = sc.length, o = Math.floor(d / n), i = ((d % n) + n) % n; return root + 12 * o + sc[i]; };
  return { sc, root, mel, d2m };
}
// "1 6 4 5", suffixes: 7 (seventh) 9 (add9) s2 s4 (sus) 6 ; "1-5" = two chords in one bar
function parseProg(str) {
  return String(str || '1 4 5 1').trim().split(/\s+/).map(tok => tok.split('-').map(c => {
    const m = /^(\d)(7|9|s2|s4|6)?$/.exec(c) || [0, '1', ''];
    const r = +m[1] - 1, x = m[2] || ''; let degs = [r, r + 2, r + 4];
    if (x === 's2') degs = [r, r + 1, r + 4]; if (x === 's4') degs = [r, r + 3, r + 4];
    if (x === '7') degs.push(r + 6); if (x === '9') degs.push(r + 6, r + 8); if (x === '6') degs.push(r + 5);
    return { r, degs, x };
  }));
}
function voicing(mids, prev, lo, hi) {
  const n = mids.length, cands = [];
  for (let inv = 0; inv < n; inv++) for (let oct = -3; oct <= 3; oct++) {
    const v = []; for (let i = 0; i < n; i++) { const k = i + inv; v.push(mids[k % n] + 12 * Math.floor(k / n) + 12 * oct); }
    if (v[0] >= lo && v[n - 1] <= hi) cands.push(v);
  }
  if (!cands.length) return mids;
  if (!prev) return cands[Math.floor(cands.length / 2)];
  const c = a => a.reduce((s, x) => s + x, 0) / a.length, pc = c(prev);
  let best = cands[0], bs = 1e9;
  for (const v of cands) { const s = Math.abs(c(v) - pc) + (prev.length === v.length ? v.reduce((a, x, i) => a + Math.abs(x - prev[i]), 0) * .3 : 0); if (s < bs) { bs = s; best = v; } }
  return best;
}

/* ---------- song form ---------- */
function sections(T, N) {
  // intro of about 4-6 seconds (videos must not start with a long near-silence)
  const bar = 60 / T.bpm * (T.ts || 4), iMax = clamp(Math.round(5.5 / bar), 1, 4);
  let intro = N >= 10 ? iMax : N >= 6 ? 1 : 0, outro = N >= 12 ? 2 : N >= 5 ? 1 : 0;
  if (T.intro != null && N >= 10) intro = T.intro;
  const PH = T.ph || (T.bpm >= 100 ? 8 : 4);
  let mid = N - intro - outro;
  const out = [];
  if (mid < 4) { // very short: one phrase that ends with a cadence
    if (intro) out.push({ s: 'I', bars: intro, E: .3 });
    out.push({ s: 'A', v: 0, cyc: 0, bars: Math.max(1, mid), E: .65 });
    if (outro) out.push({ s: 'O', bars: outro, E: .4 });
    return out;
  }
  let F = String(T.form || 'AABA').split(''); const seq = [], cnt = {};
  // short videos: no repeats before the development has been heard
  if (mid < F.length * 4) F = [...new Set(F)].sort();
  if (mid < 8) { const a = Math.floor(mid / 2); out.push(...(intro ? [{ s: 'I', bars: intro, E: .3 }] : []), { s: 'A', v: 0, cyc: 0, bars: a, E: .6 }, { s: 'B', v: 0, cyc: 0, bars: mid - a, E: .75 }, ...(outro ? [{ s: 'O', bars: outro, E: .4 }] : [])); return out; }
  // long phrases only when the whole form fits; otherwise 4-bar phrases so every song still has
  // its main melody, development and variation
  const ph = PH > 4 && mid >= F.length * PH ? PH : 4, lens = [];
  for (let m = mid; m >= 4;) { const L = m >= ph ? ph : 4; lens.push(L); m -= L; }
  const rem = mid - lens.reduce((x, y) => x + y, 0);
  if (rem) { const toI = Math.min(rem, Math.max(0, iMax + 1 - intro)); intro += toI; outro += rem - toI; }
  lens.forEach((bars, k) => { const L = F[k % F.length], cyc = Math.floor(k / F.length); cnt[L] = (cnt[L] || 0) + 1; seq.push({ s: L, v: cnt[L] - 1, cyc, bars }); });
  const arc = T.arc || 'build';
  seq.forEach((x, i) => {
    let E = { A: .55, B: .78, C: arc === 'wave' ? .45 : 1 }[x.s] || .6;
    E += Math.min(.2, x.v * .08);
    if (arc === 'build') E *= .82 + .3 * (i / Math.max(1, seq.length - 1));
    if (arc === 'calm') E = Math.min(E, .62);
    if (x.cyc >= 1 && x.v > 0 && i > 0 && seq[i - 1].cyc < x.cyc && arc !== 'calm') E = .42; // breather at the start of a new cycle
    x.E = clamp(E, .3, 1);
  });
  if (seq.length > 1 && arc !== 'calm') seq[seq.length - 1].E = Math.max(seq[seq.length - 1].E, .85);
  if (intro) out.push({ s: 'I', bars: intro, E: .36 });
  out.push(...seq);
  if (outro) out.push({ s: 'O', bars: outro, E: .38 });
  return out;
}

/* ---------- melody ---------- */
function makeMotif(r, ts, feel) {
  const lib = (CELLS[ts] && (CELLS[ts][feel] || CELLS[ts].ballad || CELLS[ts].waltz)) || CELLS[4].ballad;
  const rh = pick(r, lib); let rh2 = pick(r, lib); if (rh2 === rh) rh2 = lib[(lib.indexOf(rh) + 1) % lib.length];
  let rh3 = pick(r, lib); if (rh3 === rh) rh3 = lib[(lib.indexOf(rh) + 2) % lib.length];
  const cad = pick(r, CAD[ts] || CAD[4]);
  const st = (n, first, rest) => { const a = []; for (let i = 0; i < n; i++) a.push(i ? pick(r, rest) : pick(r, first)); return a; };
  const steps = st(rh.length, [0, 1, 2, -1, 3], [1, 1, 1, -1, -1, -1, 2, -2, 0, 3, -2, 1]);
  if (steps.slice(1).every(x => x >= 0) && steps.length > 2) steps[steps.length - 1] = -2;
  return { rh, rh2, rh3, cad, steps, steps2: st(rh2.length, [1, 2, 3], [1, 1, -1, 2, 0, 1, -1]), steps3: st(rh3.length, [-1, -2, 1], [-1, 1, -1, 2, -2, 0]), stepsC: st(cad.length, [-1, 1, 0, 2], [-1, -1, 1, -2]), lead: pick(r, [0, 2, 4]) };
}
const MVAR = ['', 'orn', 'inv', 'oct', 'swap', 'inv+orn', 'swap+oct', 'inv+swap', 'orn+oct', 'inv+oct'];
const CALT = { ballad: 'arpUp', arpUp: 'ballad', alberti: 'block', block: 'alberti', strum: 'strum', pick: 'harp', harp: 'arpUp', waltz: 'arpUp', stab: 'skank', skank: 'stab', comp: 'pad', pad: 'arpUp', pulse: 'block', bell8: 'kal', kal: 'bell8', up16: 'arpUp' };
const TYPES8 = ['mot', 'seq', 'con', 'half', 'mot', 'seq', 'con2', 'cad'];
function phraseTypes(n) { if (n === 8) return TYPES8; const t = []; for (let b = 0; b < n; b++) t.push(b === n - 1 ? 'cad' : b === 0 ? 'mot' : b % 2 ? 'seq' : 'con'); return t; }
function chordTones(ch) { return ch.degs.map(d => ((d % 7) + 7) % 7); }
function nearestTone(target, ch, allowed, want) {
  const tones = want != null ? [want] : chordTones(ch); let best = target, bd = 99;
  for (let d = target - 7; d <= target + 7; d++) { const pc = ((d % 7) + 7) % 7; if (!tones.includes(pc)) continue; if (allowed && !allowed.includes(pc) && want == null) continue; const dd = Math.abs(d - target); if (dd < bd) { bd = dd; best = d; } }
  return best;
}
function inMel(d, mel, dir) { let x = d, k = 0; while (!mel.includes(((x % 7) + 7) % 7) && k++ < 3) x += dir >= 0 ? 1 : -1; return x; }
// one phrase: notes in beats from the phrase start, scale degrees relative to the key
function phrase(M, chords, cur, ts, o) {
  const types = phraseTypes(chords.length), notes = []; const lo = o.lo, hi = o.hi, mel = o.mel;
  types.forEach((ty, b) => {
    const ch = chords[b][0];
    const rh = ty === 'con' ? M.rh2 : ty === 'con2' ? M.rh3 : (ty === 'cad' || ty === 'half') ? M.cad : M.rh;
    const stp = ty === 'con' ? M.steps2 : ty === 'con2' ? M.steps3 : (ty === 'cad' || ty === 'half') ? M.stepsC : M.steps;
    let pos = 0;
    rh.forEach((d, i) => {
      const chNow = chords[b][Math.min(chords[b].length - 1, Math.floor(pos / ts * chords[b].length))];
      let t = i === 0 && ty === 'mot' && b === 0 ? nearestTone(o.center + M.lead, chNow, mel) : cur + (stp[i] || 0);
      const strong = pos % (ts === 3 ? 3 : 2) === 0 || d >= 1.5;
      const last = i === rh.length - 1;
      if (t > hi) t = 2 * hi - t; if (t < lo) t = 2 * lo - t; // bounce back from the edge of the range, never jump an octave
      if (strong) { const dir = Math.sign(stp[i] || 0); let u = nearestTone(t, chNow, mel); if (u === cur && dir && !last) { for (let k = 1; k <= 3; k++) { const c2 = nearestTone(cur + dir * k, chNow, mel); if (c2 !== cur && c2 <= hi && c2 >= lo) { u = c2; break; } } } t = u; }
      if (last && ty === 'cad') t = nearestTone(t, chNow, null, o.final ? ((chNow.r % 7) + 7) % 7 : null);
      if (last && ty === 'half') t = nearestTone(t, chNow, null, ((chNow.r + 4) % 7 + 7) % 7);
      if (t > hi + 1) t = nearestTone(t - 2, chNow, mel); if (t < lo - 1) t = nearestTone(t + 2, chNow, mel);
      if (!strong) t = inMel(t, mel, stp[i] || 1);
      notes.push({ p: b * ts + pos, d, g: t, strong, last: last && (ty === 'cad' || ty === 'half') });
      cur = t; pos += d;
    });
  });
  return { notes, cur };
}
function vary(notes, kind, r, mel) {
  if (kind === 'orn') { const out = []; notes.forEach((n, i) => { const nx = notes[i + 1]; if (nx && n.d >= 1 && Math.abs(nx.g - n.g) >= 2 && r() < .6) { const pass = inMel(n.g + Math.sign(nx.g - n.g), mel, nx.g - n.g); out.push({ ...n, d: n.d / 2 }, { ...n, p: n.p + n.d / 2, d: n.d / 2, g: pass, strong: false }); } else out.push(n); });
    if (out.length === notes.length) { // nothing to fill in: add upper-neighbour turns on the long notes instead
      return notes.flatMap((n, i) => n.d >= 1.5 && i % 2 === 0 ? [{ ...n, d: n.d / 2 }, { ...n, p: n.p + n.d / 2, d: n.d / 4, g: inMel(n.g + 1, mel, 1), strong: false }, { ...n, p: n.p + n.d * .75, d: n.d / 4, strong: false }] : [n]);
    }
    return out; }
  if (kind === 'sparse') return notes.filter(n => n.strong || n.last).map((n, i, a) => ({ ...n, d: (a[i + 1] ? a[i + 1].p : n.p + n.d) - n.p }));
  if (kind === 'oct') return notes.map(n => ({ ...n, g: n.g + 7 }));
  return notes;
}

/* ---------- accompaniment patterns ---------- */
function compBar(pat, V, rootM, ts, E, r, add) {
  // add(offsetBeats, durBeats, midi, vel)
  const top = V[V.length - 1];
  switch (pat) {
    case 'pad': add(0, ts, V, .55); break;
    case 'block': for (let b = 0; b < ts; b++) if (E > .6 || b % 2 === 0) add(b, .5, V, b ? .5 : .62); break;
    case 'ballad': add(0, ts, [rootM - 12, rootM], .55); { const seq = [V[0], V[1], V[2] || top, V[1]]; for (let k = 1; k < ts * 2; k++) add(k / 2, 1.2, [seq[k % seq.length] + (E > .8 && k % 4 === 2 ? 12 : 0)], .38 + (k % 2 ? 0 : .06)); } break;
    case 'arpUp': { const s = [...V, ...V.map(x => x + 12)], n = E > .85 ? ts * 4 : ts * 2, st = ts / n; for (let k = 0; k < n; k++) { const i = k % (s.length * 2 - 2), idx = i < s.length ? i : s.length * 2 - 2 - i; add(k * st, st * 2.2, [s[idx]], .36 + (k % (n / ts) === 0 ? .08 : 0)); } } break;
    case 'alberti': { const s = [V[0], top, V[1], top]; for (let k = 0; k < ts * 2; k++) add(k / 2, .55, [s[k % 4]], .34 + (k % 2 ? 0 : .06)); } break;
    case 'waltz': add(0, 1, [rootM - 12], .55); add(1, .8, V, .4); add(2, .8, V, .36); break;
    case 'strum': { const P = ts === 3 ? [[0, 1], [1, 1], [2, 1], [2.5, 0]] : E > .7 ? [[0, 1], [1, 1], [1.5, 0], [2.5, 0], [3, 1], [3.5, 0]] : [[0, 1], [1.5, 0], [2, 1], [3.5, 0]]; const G = [rootM - 12, ...V.filter(x => x > rootM - 6), top + 5 > 76 ? top : top + 5].slice(0, 6); P.forEach(([b, dn]) => { const notes = dn ? G : [...G].reverse().slice(0, 4); notes.forEach((m, j) => add(b + j * (dn ? .028 : .022) * (dn ? 1 : 1), 1.6, [m], (dn ? .42 : .3) * (1 - j * .03))); }); } break;
    case 'pick': { for (let b = 0; b < ts; b++) { add(b, 1, [b % 2 ? rootM - 5 : rootM - 12], .48); add(b + .5, .9, [V[(b + 1) % V.length] + 12 * (b === ts - 1 ? 1 : 0)], .32); } add(0, 1.5, [top + 12], .3); } break;
    case 'harp': { const s = [...V, ...V.map(x => x + 12)]; s.forEach((m, j) => add(j * .09, ts, [m], .32)); if (E > .6) s.forEach((m, j) => add(ts / 2 + j * .07, ts / 2, [m + (j % 2 ? 0 : 12)], .24)); } break;
    case 'stab': [0, .75, 1.5, 2.5, 3.25].filter(b => b < ts).forEach((b, i) => { if (E > .55 || i % 2 === 0) add(b, .35, V, .46); }); break;
    case 'skank': for (let b = 0; b < ts; b++) add(b + .5, .3, V, .38); break;
    case 'comp': [[1.5, .6], [3, .5], [3.75, .3]].filter(([b]) => b < ts).forEach(([b, d], i) => { if (i < 2 || r() < .5) add(b, d, V.slice(1).concat([V[0] + 12]), .36); }); break;
    case 'pulse': for (let k = 0; k < ts * 2; k++) add(k / 2, .3, [k % 4 === 3 ? rootM + 7 : rootM], .34 + (k % 2 ? 0 : .08)); break;
    case 'bell8': { const s = [...V.map(x => x + 12)]; for (let k = 0; k < ts * 2; k++) if (E > .5 || k % 2 === 0) add(k / 2, 1, [s[(k * 2 + (k > 3 ? 1 : 0)) % s.length]], .3); } break;
    case 'kal': [0, .75, 1.5, 2, 3, 3.5].filter(b => b < ts).forEach((b, k) => add(b, .8, [V[(k * 2) % V.length] + 12], .32)); break;
    case 'up16': { const s = [...V, ...V.map(x => x + 12)]; for (let k = 0; k < ts * 4; k++) add(k / 4, .22, [s[k % s.length]], .3 + (k % 4 === 0 ? .08 : 0)); } break;
    default: add(0, ts, V, .5);
  }
}
function bassBar(pat, rootM, nextRoot, fifth, ts, E, add, scaleStep) {
  switch (pat) {
    case 'pedal': add(0, ts, rootM, .6); break;
    case 'half': add(0, ts === 3 ? 3 : 2, rootM, .62); if (ts === 4) add(2, 2, fifth, .52); break;
    case 'pop': add(0, 1.5, rootM, .64); add(1.5, .5, rootM, .45); add(2, 1, rootM, .55); if (ts === 4) add(3, 1, E > .6 ? nextRoot - 1 : rootM, .48); break;
    case 'eight': for (let k = 0; k < ts * 2; k++) add(k / 2, .45, rootM + (E > .85 && k % 2 ? 12 : 0), k % 2 ? .45 : .6); break;
    case 'walk': { const tgt = [rootM, scaleStep(1), fifth, nextRoot + (nextRoot > rootM ? -1 : 1)]; for (let b = 0; b < ts; b++) add(b, .9, tgt[b], b ? .5 : .62); } break;
    case 'bossa': add(0, 1.5, rootM, .6); add(1.5, .5, fifth, .45); add(2, 1.5, fifth, .55); if (ts === 4) add(3.5, .5, rootM, .45); break;
    case 'synco': for (let b = 0; b < ts; b++) add(b + .5, .4, rootM, .55); break;
    case 'sub': add(0, ts, rootM, .7); break;
    case 'folk': for (let b = 0; b < ts; b++) if (E > .55 || b % 2 === 0) add(b, .9, b % 2 ? fifth : rootM, b ? .48 : .6); break;
    default: add(0, ts, rootM, .6);
  }
}
const DRUMS = {
  pop: { kick: 'x.....x.x.......', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.' },
  four: { kick: 'x...x...x...x...', clap: '....x.......x...', ohat: '..x...x...x...x.', shaker: 'xxxxxxxxxxxxxxxx' },
  half: { kick: 'x.........x.....', snare: '........x.......', hat: 'x.x.x.x.x.x.xxx.' },
  breaks: { kick: 'x.....x...x.....', snare: '....x.......x..o', hat: 'xxxxxxxxxxxxxxxx' },
  bossa: { kick: 'x.....x.x.....x.', rim: 'x..x..x...x..x..', shaker: 'xxxxxxxxxxxxxxxx' },
  brush: { ride: 'x...x.x.x...x.x.', brush: '....x.......x...', kick: 'x.......o.......' },
  cine: { boom: 'x...............', tom: 'x..x..x.x...x.x.', snare: '............x.x.' },
  folk: { kick: 'x.......x.......', snap: '....x.......x...', shaker: 'x.xxx.xxx.xxx.xx' },
  lofi: { kick: 'x......x..x.....', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.' },
  world: { hand: 'x..x..x.x.x.....', tek: '..x...x...x.x..x', block: 'x...x...x...x...' },
  waltz: { kick: 'x...........', hat: '....x...x...', rim: '........x...' },
  gentle: { kick: 'x.......x.......', shaker: '..x...x...x...x.', rim: '....x.......x...' },
};
const KITLEV = { kick: .9, snare: .6, clap: .55, hat: .28, ohat: .25, shaker: .2, rim: .35, brush: .4, ride: .3, tom: .55, boom: .9, crash: .35, hand: .55, tek: .35, block: .28, snap: .4, gong: .5, swell: .4 };

/* ---------- composer ---------- */
function compose(T, len, opt) {
  opt = opt || {};
  const r = rng(T.seed || hash(T.id)), ts = T.ts || 4, spb = 60 / T.bpm, bar = spb * ts;
  const tail = clamp(bar * 1.1, 1.8, 3.4), N = Math.max(2, Math.floor((len - tail) / bar));
  const secs = sections(T, N), K = tonal(T), mel = K.mel;
  const prog = {}; for (const k of ['A', 'B', 'C', 'I', 'O']) prog[k] = parseProg((T.prog && T.prog[k]) || (k === 'C' ? (T.prog && T.prog.B) : (T.prog && T.prog.A)));
  const motif = { A: makeMotif(rng(hash(T.id + 'A') ^ (T.seed || 0)), ts, T.feel || 'ballad'), B: makeMotif(rng(hash(T.id + 'B') ^ (T.seed || 0)), ts, T.feelB || T.feel || 'ballad') };
  motif.C = T.arc === 'wave' ? motif.B : motif.A;
  const lay = Object.assign({}, DEFLAY, T.lay || {}), on = (k, E) => E >= lay[k];
  const sw = T.sw || 0, swing = p => { const f = p - Math.floor(p); return (sw && Math.abs(f - .5) < 1e-6) ? p + (sw - .5) : p; };
  const lead = T.lead || 'piano', lead2 = T.lead2 || 'strings', compI = (T.comp || 'piano:ballad').split(':'), bassI = (T.bass || 'softbass:half').split(':'), padI = T.pad || '', arpI = (T.arp || '').split(':');
  const ev = [], human = T.tight ? 0 : .008;
  const at = (barI, beat) => Math.max(0, barI * bar + swing(beat) * spb + (human ? (r() - .5) * human : 0));
  let prevV = null, prevPad = null, b0 = 0, cur = 9, keyLift = 0;
  const cLo = T.clo || 50, cHi = T.chi || 72, center = (T.center != null ? T.center : 4), lo = center - 5, hi = center + 6;
  secs.forEach((S, si) => {
    const P = prog[S.s] || prog.A, E = S.E, next = secs[si + 1];
    keyLift = (S.s === 'A' && S.cyc >= 1 && next && next.s === 'O' && T.lift !== false && T.bpm >= 70) ? 2 : keyLift;
    const lift = keyLift;
    const chordAt = b => P[Math.floor(b / (T.bpc || 1)) % P.length];
    // melody
    if ('ABC'.includes(S.s) || (S.s === 'O' && T.outroLead !== false) || (S.s === 'I' && T.introLead && S.bars >= 2)) {
      const chords = []; for (let b = 0; b < S.bars; b++) chords.push(chordAt(b));
      const M = S.s === 'O' || S.s === 'I' ? motif.A : motif[S.s];
      const isLast = !next || next.s === 'O' || S.s === 'O';
      // every repeat of a section is a new variation: ornaments, octave, inverted contour, swapped rhythm
      const vk = 'ABC'.includes(S.s) ? MVAR[S.v % MVAR.length] : '';
      let Mx = M;
      if (vk.includes('inv')) Mx = { ...M, steps: M.steps.map((x, i) => i ? -x : x), steps2: M.steps2.map(x => -x), lead: (M.lead + 2) % 6 };
      if (vk.includes('swap')) Mx = { ...Mx, rh: M.rh2, rh2: M.rh, steps: Mx.steps2.concat(Mx.steps).slice(0, M.rh2.length), steps2: Mx.steps.concat(Mx.steps2).slice(0, M.rh.length) };
      let { notes, cur: c2 } = phrase(Mx, chords, cur, ts, { lo, hi, mel, center, final: isLast });
      cur = c2;
      let li = lead, octUp = 0;
      if (S.s === 'I') notes = vary(notes, 'sparse', r, mel);
      if (S.s === 'O') notes = vary(notes, 'sparse', r, mel);
      if (vk.includes('orn')) notes = vary(notes, 'orn', r, mel);
      if (vk.includes('oct') || (S.s === 'C' && T.arc !== 'wave' && S.v === 0)) octUp = 7;
      if (S.s === 'C' && T.arc === 'wave') { notes = vary(notes, 'sparse', r, mel); li = T.leadC || lead2; }
      if (S.s === 'B' && T.leadB) li = T.leadB;
      if (S.s === 'A' && S.v >= 3 && S.v % 2 === 1 && T.leadAlt) li = T.leadAlt;
      if (T.noOct) octUp = 0;
      const lv = (S.s === 'I' || S.s === 'O' ? .45 : .62) + .25 * E;
      notes.forEach(n => {
        const m = K.d2m(n.g + octUp) + (T.loct || 0) * 12 + lift, t = at(b0, n.p), d = n.d * spb * (T.leg || .95);
        const v = clamp(lv * (n.strong ? 1 : .86) * (n.last ? 1.05 : 1), .2, 1);
        ev.push({ i: li, t, d, m, v, role: 'lead' });
        if (on('dbl', E) && T.dbl && 'ABC'.includes(S.s)) ev.push({ i: T.dbl, t, d, m: m + 12, v: v * .5, role: 'dbl' });
        if (on('lead2', E) && 'ABC'.includes(S.s) && n.strong && T.harm !== false) ev.push({ i: lead2, t, d: Math.max(d, spb), m: K.d2m(n.g + octUp - 2) + (T.loct || 0) * 12 + lift, v: v * .55, role: 'lead2' });
      });
    }
    // accompaniment, bar by bar
    for (let b = 0; b < S.bars; b++) {
      const gb = b0 + b, ch = chordAt(b)[0], mids = ch.degs.map(d => K.d2m(d) + lift);
      const nx = (b + 1 < S.bars ? chordAt(b + 1)[0] : next ? (prog[next.s] || prog.A)[0][0] : ch);
      let rootM = K.d2m(ch.r) + lift; while (rootM > 47) rootM -= 12; while (rootM < 36) rootM += 12;
      let nextRoot = K.d2m(nx.r) + lift; while (nextRoot > rootM + 6) nextRoot -= 12; while (nextRoot < rootM - 6) nextRoot += 12;
      const fifth = K.d2m(ch.r + 4) + lift - (K.d2m(ch.r) + lift) + rootM;
      const V = voicing(mids, prevV, cLo, cHi); prevV = V;
      // pad
      if (padI && on('pad', E)) { const PV = voicing(mids.map(x => x + 12), prevPad, 55, 79); prevPad = PV; ev.push({ i: padI, t: at(gb, 0), d: bar * 1.02, m: PV, v: .4 + .3 * E, role: 'pad' }); }
      // comp
      if (on('comp', E) && compI[0] !== 'none') {
        const alt = (S.v % 2 === 1 || S.cyc % 2 === 1) && S.s !== 'O' && S.s !== 'I';
        const pat = (S.s === 'I' && T.introComp) || (E < .45 && compI[1] === 'strum' ? 'pick' : alt ? (T.compAlt || CALT[compI[1]] || compI[1]) : compI[1]);
        compBar(pat, V, rootM + 12, ts, E, r, (o, d, ms, v) => ms.forEach(m => ev.push({ i: compI[0], t: at(gb, o), d: d * spb, m, v: v * (.75 + .35 * E), role: 'comp' })));
      }
      // bass
      if (on('bass', E) && bassI[0] !== 'none') {
        const pat = E < .45 && !['pedal', 'sub'].includes(bassI[1]) ? 'half' : bassI[1];
        const stepUp = k => { let m = K.d2m(ch.r + k) + lift; while (m > rootM + 12) m -= 12; while (m < rootM) m += 12; return m; };
        bassBar(pat, rootM, nextRoot, fifth, ts, E, (o, d, m, v) => ev.push({ i: bassI[0], t: at(gb, o), d: d * spb, m, v: v * (.8 + .3 * E), role: 'bass' }), stepUp);
      }
      // arp / ostinato
      if (arpI[0] && on('arp', E) && S.s !== 'O') compBar(arpI[1] || 'arpUp', V.map(x => x + 12), rootM + 24, ts, E, r, (o, d, ms, v) => ms.forEach(m => ev.push({ i: arpI[0], t: at(gb, o), d: d * spb, m, v: v * (.7 + .3 * E), role: 'arp' })));
      // drums
      if (T.drum && T.drum !== 'none' && (on('drum', E) || (on('perc', E) && T.percLite !== false))) {
        const full = on('drum', E), pat = DRUMS[T.drum] || DRUMS.pop, steps = ts * 4;
        for (const [s, str] of Object.entries(pat)) {
          if (!full && !['shaker', 'rim', 'hat', 'ride', 'block', 'tek', 'snap'].includes(s)) continue;
          if (S.s === 'O' && b === S.bars - 1 && s !== 'kick' && s !== 'boom') continue;
          for (let k = 0; k < Math.min(steps, str.length); k++) {
            const c = str[k]; if (c === '.') continue; if (!full && k % 4 !== 0 && s !== 'shaker') continue;
            if (E < .62 && (s === 'hat' || s === 'shaker') && k % 2) continue;
            const sv = (S.v % 2 === 1 && s === 'hat' && k % 8 === 6) ? 'ohat' : (S.cyc % 2 === 1 && s === 'ride' && k % 4 === 2) ? 'rim' : s;
            ev.push({ i: 'kit', s: sv, t: at(gb, k / 4), v: (c === 'X' ? 1 : c === 'o' ? .45 : .8) * (.7 + .35 * E) * (.92 + r() * .16), role: 'drum' });
          }
        }
        // fill into the next section
        if (full && b === S.bars - 1 && next && next.E > E + .05 && next.s !== 'O') {
          const f = T.drum === 'cine' ? 'tom' : T.drum === 'brush' ? 'brush' : ['world'].includes(T.drum) ? 'hand' : 'snare';
          for (let k = 0; k < 4; k++) ev.push({ i: 'kit', s: f, t: at(gb, ts - 1 + k / 4), v: .5 + k * .12, role: 'drum' });
        }
      }
      // section starts: crash / boom / gong, risers
      if (b === 0 && si > 0 && 'ABC'.includes(S.s) && E >= .75 && T.drum && T.drum !== 'none') ev.push({ i: 'kit', s: T.kitAccent || (T.drum === 'world' ? 'gong' : T.drum === 'cine' ? 'boom' : 'crash'), t: at(gb, 0), v: .7 * E, role: 'fx' });
      if (b === S.bars - 1 && next && next.E - E > .15 && T.riser) ev.push({ i: 'kit', s: 'swell', t: at(gb, 0), v: .55, role: 'fx', d: bar });
      // pumping (electronic sidechain feel)
      if (T.pump && on('drum', E)) for (let k = 0; k < ts; k++) ev.push({ i: 'pump', t: at(gb, k), role: 'fx' });
    }
    b0 += S.bars;
  });
  // final chord: rings out to the end
  const tEnd = N * bar, fch = parseProg((T.prog && T.prog.end) || '1')[0][0], fm = fch.degs.map(d => K.d2m(d) + keyLift);
  const FV = voicing(fm, prevV, cLo, cHi); let fr = K.d2m(fch.r) + keyLift; while (fr > 47) fr -= 12; while (fr < 36) fr += 12;
  const ring = len - tEnd + .5;
  if (compI[0] !== 'none') FV.forEach(m => ev.push({ i: compI[0], t: tEnd, d: ring, m: m, v: .5, role: 'comp' }));
  ev.push({ i: lead, t: tEnd, d: ring, m: K.d2m(nearestTone(cur, fch, null, ((fch.r % 7) + 7) % 7)) + (T.loct || 0) * 12 + keyLift, v: .5, role: 'lead' });
  if (padI) ev.push({ i: padI, t: tEnd, d: ring, m: voicing(fm.map(x => x + 12), prevPad, 55, 79), v: .45, role: 'pad' });
  if (bassI[0] !== 'none') ev.push({ i: bassI[0], t: tEnd, d: ring, m: fr, v: .55, role: 'bass' });
  if (T.endHit) ev.push({ i: 'kit', s: T.endHit, t: tEnd, v: .55, role: 'fx' });
  // textures (nature, vinyl) across the whole piece
  for (const x of (T.tex || [])) ev.push({ i: 'tex', s: x, t: 0, d: len, v: 1, role: 'tex' });
  ev.sort((a, b) => a.t - b.t);
  return { ev, secs, bar, spb, N, tail, len, bpm: T.bpm };
}
function natural(T) { const ts = T.ts || 4, bar = 60 / T.bpm * ts, PH = T.ph || (T.bpm >= 100 ? 8 : 4); const n = String(T.form || 'AABA').length * PH + (T.bpm >= 100 ? 4 : 2) + 2; return Math.round(n * bar + clamp(bar * 1.1, 1.8, 3.4)); }

/* ---------- sounds ---------- */
const NOISE = (() => { const r = rng(12345), a = new Float32Array(SR * 2); for (let i = 0; i < a.length; i++) a[i] = r() * 2 - 1; return a; })();
const bufCache = new Map();
function mkBuf(ctx, data, sr) { const b = ctx.createBuffer(1, data.length, sr || SR); b.copyToChannel(data, 0); return b; }
function ks(ctx, kind, m) {
  const key = kind + m; if (bufCache.has(key)) return bufCache.get(key);
  const P = { guitar: [.45, .9965, 2.6], steel: [.75, .9975, 3], harp: [.6, .9986, 3.4], koto: [.85, .9972, 3], uke: [.7, .993, 1.6], pizz: [.4, .988, 1], upright: [.32, .9945, 2.2], mando: [.85, .992, 1.6] }[kind] || [.5, .996, 2.5];
  const f = mtof(m), N = Math.max(2, Math.round(SR / f - .5)), L = Math.floor(SR * P[2]), out = new Float32Array(L), line = new Float32Array(N);
  const r = rng(hash(key)); let lp = 0; for (let i = 0; i < N; i++) { lp += ((r() * 2 - 1) - lp) * P[0]; line[i] = lp; }
  const loss = Math.pow(P[1], 440 / Math.max(80, f) * .25 + .75); let idx = 0, pk = 0;
  for (let i = 0; i < L; i++) { const a = line[idx], b = line[(idx + 1) % N]; out[i] = a; line[idx] = loss * .5 * (a + b); idx = (idx + 1) % N; const ab = Math.abs(a); if (ab > pk) pk = ab; }
  if (pk > 0) for (let i = 0; i < L; i++) out[i] /= pk;
  const res = { data: out, rate: f * (N + .5) / SR }; bufCache.set(key, res); return res;
}
function drum(name) {
  if (bufCache.has('d' + name)) return bufCache.get('d' + name);
  const r = rng(hash(name)), L = Math.floor(SR * ({ kick: .45, snare: .3, clap: .35, hat: .08, ohat: .45, shaker: .12, rim: .08, brush: .35, ride: 1.6, crash: 2.6, tom: .6, boom: 3, hand: .4, tek: .1, block: .12, gong: 5, snap: .1, swell: 2 }[name] || .4)), a = new Float32Array(L);
  let ph = 0, lp = 0, lp2 = 0;
  for (let i = 0; i < L; i++) {
    const t = i / SR, n = r() * 2 - 1; lp += (n - lp) * .25; const hp = n - lp; lp2 += (n - lp2) * .06;
    let v = 0;
    switch (name) {
      case 'kick': { const f = 48 + 110 * Math.exp(-t / .035); ph += 2 * Math.PI * f / SR; v = Math.sin(ph) * Math.exp(-t / .13) + (t < .003 ? n * .4 : 0); break; }
      case 'snare': { ph += 2 * Math.PI * 185 / SR; v = Math.sin(ph) * Math.exp(-t / .05) * .55 + hp * Math.exp(-t / .09) * .9; break; }
      case 'clap': { const e = [0, .011, .022].reduce((s, o) => s + (t >= o ? Math.exp(-(t - o) / .006) : 0), 0) + (t > .022 ? Math.exp(-(t - .022) / .08) * .6 : 0); v = (hp * .8 + lp * .4) * e * .7; break; }
      case 'hat': v = hp * Math.exp(-t / .018) * .9; break;
      case 'ohat': v = hp * Math.exp(-t / .16) * .7; break;
      case 'shaker': v = hp * (t < .012 ? t / .012 : Math.exp(-(t - .012) / .045)) * .7; break;
      case 'rim': { ph += 2 * Math.PI * 1700 / SR; v = Math.sin(ph) * Math.exp(-t / .012) + n * Math.exp(-t / .004) * .5; break; }
      case 'brush': v = lp2 * 2.2 * (t < .035 ? t / .035 : Math.exp(-(t - .035) / .12)); break;
      case 'ride': { const fs = [367, 491, 562, 657, 771, 907]; v = fs.reduce((s, f) => s + (Math.sin(2 * Math.PI * f * 3.1 * t) > 0 ? 1 : -1), 0) / 6 * Math.exp(-t / .55) * .25 + hp * Math.exp(-t / .3) * .15; break; }
      case 'crash': v = hp * (t < .005 ? t / .005 : Math.exp(-(t - .005) / .75)) * .8; break;
      case 'swell': v = hp * Math.pow(t / 2, 2.2) * .8; break;
      case 'tom': { const f = 85 + 60 * Math.exp(-t / .08); ph += 2 * Math.PI * f / SR; v = Math.sin(ph) * Math.exp(-t / .26) + n * Math.exp(-t / .01) * .2; break; }
      case 'boom': { const f = 34 + 30 * Math.exp(-t / .25); ph += 2 * Math.PI * f / SR; v = Math.sin(ph) * Math.exp(-t / .9) + lp2 * Math.exp(-t / .3) * 1.2; break; }
      case 'hand': { const f = 110 + 40 * Math.exp(-t / .05); ph += 2 * Math.PI * f / SR; v = Math.sin(ph) * Math.exp(-t / .18) + hp * Math.exp(-t / .012) * .4; break; }
      case 'tek': { ph += 2 * Math.PI * 820 / SR; v = Math.sin(ph) * Math.exp(-t / .02) * .6 + hp * Math.exp(-t / .012) * .6; break; }
      case 'block': v = Math.sin(2 * Math.PI * 1250 * t) * Math.exp(-t / .03) + Math.sin(2 * Math.PI * 2900 * t) * Math.exp(-t / .01) * .3; break;
      case 'gong': v = [1, 1.48, 2.03, 2.71, 3.12].reduce((s, k, j) => s + Math.sin(2 * Math.PI * 98 * k * t + j) * Math.exp(-t / (3.5 - j * .5)) / (j + 1), 0) * Math.min(1, t / .02) * .5; break;
      case 'snap': v = hp * Math.exp(-t / .014); break;
    }
    a[i] = v;
  }
  let pk = 0; for (let i = 0; i < L; i++) pk = Math.max(pk, Math.abs(a[i])); if (pk) for (let i = 0; i < L; i++) a[i] /= pk;
  bufCache.set('d' + name, a); return a;
}
function impulse(ctx, secs, damp) {
  const L = Math.floor(ctx.sampleRate * secs), b = ctx.createBuffer(2, L, ctx.sampleRate), r = rng(777);
  for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let lp = 0; for (let i = 0; i < L; i++) { const t = i / ctx.sampleRate, k = Math.min(.95, .2 + damp * t / secs); lp += ((r() * 2 - 1) - lp) * (1 - k); d[i] = t < .012 ? 0 : lp * Math.exp(-6.9 * t / secs); } }
  return b;
}
const HARM = { piano: [0, 1, .55, .32, .22, .14, .09, .06, .045, .03, .02, .015], warm: [0, 1, .35, .14, .06, .03], reed: [0, 1, .55, .45, .32, .28, .18, .14, .1] };
function inst(ctx) {
  const pws = {}; const pw = n => pws[n] || (pws[n] = (() => { const h = HARM[n], re = new Float32Array(h.length), im = Float32Array.from(h); return ctx.createPeriodicWave(re, im); })());
  const lfo = (() => { const o = ctx.createOscillator(); o.frequency.value = 5.1; const g = ctx.createGain(); g.gain.value = 9; o.connect(g); o.start(0); return g; })();
  const osc = (type, f, t, end, det) => { const o = ctx.createOscillator(); if (HARM[type]) o.setPeriodicWave(pw(type)); else o.type = type; o.frequency.value = f; if (det) o.detune.value = det; o.start(t); o.stop(end); return o; };
  const env = (g, t, a, peak, d, rel, decayTau, sus) => { const p = g.gain; p.setValueAtTime(0, t); p.linearRampToValueAtTime(peak, t + a); if (decayTau) p.setTargetAtTime(peak * (sus == null ? 0 : sus), t + a, decayTau); p.setTargetAtTime(0, t + Math.max(a + .01, d), rel); };
  const G = () => ctx.createGain(), F = (type, f, q) => { const b = ctx.createBiquadFilter(); b.type = type; b.frequency.value = f; if (q != null) b.Q.value = q; return b; };
  const ab = new Map(), getB = (k, data) => ab.get(k) || (ab.set(k, mkBuf(ctx, data)), ab.get(k)), noiseB = () => getB('noise', NOISE);
  const pluck = kind => (o, e) => { const K = ks(ctx, kind, e.m), b = ctx.createBufferSource(); b.buffer = getB(kind + e.m, K.data); b.playbackRate.value = K.rate; const g = G(); g.gain.setValueAtTime(e.v * .5, e.t); g.gain.setTargetAtTime(0, e.t + Math.max(.05, e.d), kind === 'harp' ? .5 : .12); b.connect(g).connect(o); b.start(e.t); b.stop(e.t + Math.min(K.data.length / SR / K.rate, e.d + 1.5)); };
  return {
    piano(o, e) { const f = mtof(e.m), end = e.t + e.d + 1.2, lp = F('lowpass', Math.min(16000, f * (6 + 10 * e.v)), .4); lp.frequency.setTargetAtTime(Math.max(f * 1.6, 500), e.t + .02, .45 + Math.max(0, 80 - e.m) * .01); const g = G(); const pk = e.v * .3, tau = clamp(2.8 - (e.m - 40) * .035, .5, 2.8); g.gain.setValueAtTime(0, e.t); g.gain.linearRampToValueAtTime(pk, e.t + .004); g.gain.setTargetAtTime(pk * .42, e.t + .004, .13); if (e.d > .3) g.gain.setTargetAtTime(0, e.t + .3, tau); g.gain.setTargetAtTime(0, e.t + Math.max(.05, e.d), .1); osc('piano', f, e.t, end).connect(lp); const o2 = osc('piano', f, e.t, end, 2.5), g2 = G(); g2.gain.value = .5; o2.connect(g2).connect(lp); lp.connect(g).connect(o); },
    epiano(o, e) { const f = mtof(e.m), end = e.t + e.d + 1.5, c = osc('sine', f, e.t, end), m = osc('sine', f, e.t, end), mg = G(); mg.gain.setValueAtTime(f * 2.4 * e.v, e.t); mg.gain.setTargetAtTime(f * .35, e.t, .35); m.connect(mg).connect(c.frequency); const t2 = osc('sine', f * 14, e.t, e.t + .2), tg = G(); tg.gain.setValueAtTime(f * .8, e.t); tg.gain.setTargetAtTime(0, e.t, .03); t2.connect(tg).connect(c.frequency); const g = G(); env(g, e.t, .003, e.v * .26, e.d, .15, 1.5, .25); c.connect(g).connect(o); },
    strings(o, e) { const f = mtof(e.m), end = e.t + e.d + 1, lp = F('lowpass', 1500 + e.v * 1800, .5), g = G(); [-7, 0, 7].forEach(dt => { const s = osc('sawtooth', f, e.t, end, dt); lfo.connect(s.detune); s.connect(lp); }); env(g, e.t, e.d < .4 ? .04 : .3, e.v * .075, e.d, e.d < .4 ? .08 : .42); lp.connect(g).connect(o); },
    pad(o, e) { const ms = Array.isArray(e.m) ? e.m : [e.m]; ms.forEach(mm => { const f = mtof(mm), end = e.t + e.d + 1.8, lp = F('lowpass', 700 + e.v * 700, .7), g = G(); lp.frequency.setValueAtTime(500, e.t); lp.frequency.linearRampToValueAtTime(900 + e.v * 900, e.t + e.d * .5); [-10, 10].forEach(dt => osc('sawtooth', f, e.t, end, dt).connect(lp)); osc('triangle', f / 2, e.t, end).connect(lp); env(g, e.t, Math.min(.9, e.d * .4), e.v * .05, e.d, .9); lp.connect(g).connect(o); }); },
    warmpad(o, e) { const ms = Array.isArray(e.m) ? e.m : [e.m]; ms.forEach(mm => { const f = mtof(mm), end = e.t + e.d + 1.8, g = G(); [-6, 6].forEach(dt => { const s = osc('warm', f, e.t, end, dt); lfo.connect(s.detune); s.connect(g); }); env(g, e.t, Math.min(1.2, e.d * .45), e.v * .07, e.d, 1.1); g.connect(o); }); },
    choir(o, e) { const ms = Array.isArray(e.m) ? e.m : [e.m]; ms.forEach(mm => { const f = mtof(mm), end = e.t + e.d + 1.5, g = G(), f1 = F('bandpass', 620, 4), f2 = F('bandpass', 1080, 5), mix = G(); mix.gain.value = 1; [-5, 5].forEach(dt => { const s = osc('sawtooth', f, e.t, end, dt); lfo.connect(s.detune); s.connect(f1); s.connect(f2); }); f1.connect(mix); f2.connect(mix); env(g, e.t, .5, e.v * .22, e.d, .8); mix.connect(g).connect(o); }); },
    brass(o, e) { const f = mtof(e.m), end = e.t + e.d + .8, lp = F('lowpass', 500, 1.2), g = G(); lp.frequency.setValueAtTime(400, e.t); lp.frequency.linearRampToValueAtTime(900 + 1800 * e.v, e.t + .22); lp.frequency.setTargetAtTime(1300, e.t + .3, .4); [0, 6].forEach(dt => osc('sawtooth', f, e.t, end, dt).connect(lp)); env(g, e.t, .14, e.v * .07, e.d, .3); lp.connect(g).connect(o); },
    flute(o, e) { const f = mtof(e.m), end = e.t + e.d + .5, g = G(), s = osc('sine', f, e.t, end); lfo.connect(s.detune); s.connect(g); const h = osc('triangle', f * 2, e.t, end), hg = G(); hg.gain.value = .08; h.connect(hg).connect(g); const nb = ctx.createBufferSource(); nb.buffer = noiseB(); nb.loop = true; const bp = F('bandpass', f * 2, 2), ng = G(); ng.gain.value = .06; nb.connect(bp).connect(ng).connect(g); nb.start(e.t, (e.t * 7.3) % 1.5); nb.stop(end); env(g, e.t, .07, e.v * .2, e.d, .12); g.connect(o); },
    dizi(o, e) { const f = mtof(e.m), end = e.t + e.d + .5, g = G(), s = osc('sine', f, e.t, end), lp = F('lowpass', 3500, .7); s.detune.setValueAtTime(-35, e.t); s.detune.linearRampToValueAtTime(0, e.t + .07); lfo.connect(s.detune); s.connect(g); const sa = osc('sawtooth', f, e.t, end), sg = G(); sg.gain.value = .05; sa.connect(lp).connect(sg).connect(g); const nb = ctx.createBufferSource(); nb.buffer = noiseB(); nb.loop = true; const bp = F('bandpass', f * 1.5, 1.5), ng = G(); ng.gain.value = .11; nb.connect(bp).connect(ng).connect(g); nb.start(e.t, (e.t * 3.1) % 1.5); nb.stop(end); env(g, e.t, .05, e.v * .19, e.d, .1); g.connect(o); },
    shaku(o, e) { const f = mtof(e.m), end = e.t + e.d + .6, g = G(), s = osc('sine', f, e.t, end); s.detune.setValueAtTime(-70, e.t); s.detune.linearRampToValueAtTime(0, e.t + .16); lfo.connect(s.detune); s.connect(g); const nb = ctx.createBufferSource(); nb.buffer = noiseB(); nb.loop = true; const bp = F('bandpass', f * 1.2, 1.1), ng = G(); ng.gain.value = .22; nb.connect(bp).connect(ng).connect(g); nb.start(e.t, (e.t * 5.7) % 1.5); nb.stop(end); env(g, e.t, .16, e.v * .2, e.d, .25); g.connect(o); },
    erhu(o, e) { const f = mtof(e.m), end = e.t + e.d + .5, s = osc('sawtooth', f, e.t, end), bp = F('bandpass', 1300, .7), lp = F('lowpass', 3200, .5), g = G(), deep = G(); deep.gain.value = 1.8; lfo.connect(deep).connect(s.detune); s.detune.setValueAtTime(-50, e.t); s.detune.linearRampToValueAtTime(0, e.t + .1); s.connect(bp).connect(lp).connect(g); env(g, e.t, .1, e.v * .2, e.d, .18); g.connect(o); },
    bell(o, e) { const f = mtof(e.m), end = e.t + Math.max(e.d, 1.5) + 1, c = osc('sine', f, e.t, end), m = osc('sine', f * 3.5, e.t, end), mg = G(); mg.gain.setValueAtTime(f * 1.4 * e.v, e.t); mg.gain.setTargetAtTime(0, e.t, .4); m.connect(mg).connect(c.frequency); const g = G(); env(g, e.t, .002, e.v * .13, Math.max(e.d, 1.2), .8, 1.1, 0); c.connect(g).connect(o); },
    celesta(o, e) { const f = mtof(e.m), end = e.t + 1.6, c = osc('sine', f, e.t, end), h = osc('sine', f * 4, e.t, e.t + .3), hg = G(), g = G(); hg.gain.setValueAtTime(.25, e.t); hg.gain.setTargetAtTime(0, e.t, .04); h.connect(hg).connect(g); c.connect(g); env(g, e.t, .002, e.v * .16, 1.2, .4, .5, 0); g.connect(o); },
    marimba(o, e) { const f = mtof(e.m), end = e.t + 1, c = osc('sine', f, e.t, end), h = osc('sine', f * 4, e.t, e.t + .2), hg = G(), g = G(); hg.gain.setValueAtTime(.3, e.t); hg.gain.setTargetAtTime(0, e.t, .02); h.connect(hg).connect(g); c.connect(g); env(g, e.t, .002, e.v * .26, Math.min(e.d, .9), .15, .28, 0); g.connect(o); },
    vibes(o, e) { const f = mtof(e.m), end = e.t + Math.max(e.d, .6) + 1.2, c = osc('sine', f, e.t, end), h = osc('sine', f * 4, e.t, e.t + .4), hg = G(), g = G(), tr = G(); hg.gain.setValueAtTime(.12, e.t); hg.gain.setTargetAtTime(0, e.t, .08); h.connect(hg).connect(g); c.connect(g); env(g, e.t, .003, e.v * .2, Math.max(e.d, .6), .5, 1.2, 0); const tl = osc('sine', 5.5, e.t, end), tg = G(); tg.gain.value = .25; tl.connect(tg).connect(tr.gain); tr.gain.value = .75; g.connect(tr).connect(o); },
    kalimba(o, e) { const f = mtof(e.m), end = e.t + 1.4, c = osc('sine', f, e.t, end), h = osc('sine', f * 5.4, e.t, e.t + .15), hg = G(), g = G(); hg.gain.setValueAtTime(.35, e.t); hg.gain.setTargetAtTime(0, e.t, .015); h.connect(hg).connect(g); c.connect(g); env(g, e.t, .002, e.v * .24, 1, .3, .45, 0); g.connect(o); },
    synth(o, e) { const f = mtof(e.m), end = e.t + e.d + .5, lp = F('lowpass', 2600, 2), g = G(); lp.frequency.setValueAtTime(3200 * e.v + 800, e.t); lp.frequency.setTargetAtTime(1300, e.t, .2); osc('square', f, e.t, end, -4).connect(lp); osc('sawtooth', f, e.t, end, 4).connect(lp); env(g, e.t, .01, e.v * .07, e.d, .12, .4, .7); lp.connect(g).connect(o); },
    splk(o, e) { const f = mtof(e.m), end = e.t + .9, lp = F('lowpass', 4000, 3), g = G(); lp.frequency.setValueAtTime(5000, e.t); lp.frequency.setTargetAtTime(500, e.t, .07); [-8, 8].forEach(dt => osc('sawtooth', f, e.t, end, dt).connect(lp)); env(g, e.t, .003, e.v * .09, Math.min(e.d, .5), .12, .2, .1); lp.connect(g).connect(o); },
    sub(o, e) { const f = mtof(e.m), end = e.t + e.d + .4, g = G(), lp = F('lowpass', 420, .6); osc('sine', f, e.t, end).connect(g); const t = osc('triangle', f, e.t, end), tg = G(); tg.gain.value = .35; t.connect(lp).connect(tg).connect(g); env(g, e.t, .02, e.v * .42, e.d * .95, .08); g.connect(o); },
    synbass(o, e) { const f = mtof(e.m), end = e.t + e.d + .3, lp = F('lowpass', 300, 4), g = G(); lp.frequency.setValueAtTime(1200 * e.v + 200, e.t); lp.frequency.setTargetAtTime(240, e.t, .09); osc('sawtooth', f, e.t, end).connect(lp); osc('sine', f, e.t, end).connect(g); env(g, e.t, .005, e.v * .3, e.d * .9, .06); lp.connect(g).connect(o); },
    softbass(o, e) { const f = mtof(e.m), end = e.t + e.d + .4, lp = F('lowpass', 650, .8), g = G(); osc('triangle', f, e.t, end).connect(lp); osc('sine', f, e.t, end).connect(lp); env(g, e.t, .008, e.v * .36, e.d * .92, .08, .9, .55); lp.connect(g).connect(o); },
    guitar: pluck('guitar'), steel: pluck('steel'), harp: pluck('harp'), koto: pluck('koto'), uke: pluck('uke'), pizz: pluck('pizz'), upright: pluck('upright'), mando: pluck('mando'),
  };
}
// mixing levels, reverb send, filter colour per instrument
const MIX = {
  piano: [.95, .3], epiano: [.9, .28], strings: [1, .45], pad: [.9, .55], warmpad: [.8, .5], choir: [.7, .6], brass: [.85, .4], flute: [.85, .35], dizi: [.8, .35], shaku: [.85, .45], erhu: [.8, .35],
  bell: [.6, .5], celesta: [.6, .45], marimba: [.8, .25], vibes: [.75, .35], kalimba: [.75, .35], synth: [.65, .3], splk: [.7, .35], sub: [1, .02], synbass: [.9, .03], softbass: [.95, .04],
  guitar: [.75, .22], steel: [.7, .22], harp: [.7, .45], koto: [.75, .35], uke: [.65, .2], pizz: [.7, .3], upright: [1, .06], mando: [.6, .25], kit: [.75, .12], tex: [.5, .35],
};
const ROLEGAIN = { lead: 1, lead2: .55, dbl: .5, comp: .75, pad: .8, bass: .9, arp: .55, drum: 1, fx: .9, tex: 1 };
const PAN = { lead: 0, lead2: -.28, dbl: .3, comp: .18, pad: 0, bass: 0, arp: -.22, drum: 0, fx: 0, tex: 0 };

function texture(ctx, out, name, len, seed) {
  const r = rng(seed), src = ctx.createBufferSource(); src.loop = true;
  if (name === 'vinyl') { const L = SR * 3, a = new Float32Array(L), rr = rng(seed + 1); for (let i = 0; i < L; i++) a[i] = (rr() < .0009 ? (rr() * 2 - 1) : 0) + (rr() * 2 - 1) * .015; src.buffer = mkBuf(ctx, a); } else src.buffer = mkBuf(ctx, NOISE);
  const n = Math.max(4, Math.ceil(len * 2)), curve = new Float32Array(n), g = ctx.createGain(), f = ctx.createBiquadFilter();
  if (name === 'wind') { f.type = 'bandpass'; f.Q.value = 1.6; let v = .5; for (let i = 0; i < n; i++) { v = clamp(v + (r() - .5) * .25, .1, 1); curve[i] = 300 + 700 * v; } f.frequency.setValueCurveAtTime(curve, 0, len); const gc = curve.map(x => .1 + (x - 300) / 700 * .25); g.gain.setValueCurveAtTime(gc, 0, len); }
  else if (name === 'water') { f.type = 'bandpass'; f.Q.value = .8; f.frequency.value = 2200; const m = Math.ceil(len * 12), gc = new Float32Array(m); for (let i = 0; i < m; i++) gc[i] = .05 + r() * .12; g.gain.setValueCurveAtTime(gc, 0, len); }
  else if (name === 'vinyl') { f.type = 'highpass'; f.type = 'highpass'; f.frequency.value = 900; g.gain.value = .35; }
  else if (name === 'birds') { f.type = 'highpass'; f.frequency.value = 20000; g.gain.value = 0; for (let t = 1 + r() * 3; t < len - 1; t += 2.5 + r() * 5) { const k = 2 + Math.floor(r() * 4), base = 2600 + r() * 1800; for (let j = 0; j < k; j++) { const o = ctx.createOscillator(), og = ctx.createGain(), t0 = t + j * (.09 + r() * .06); o.frequency.setValueAtTime(base, t0); o.frequency.exponentialRampToValueAtTime(base * (1.3 + r() * .4), t0 + .05); o.frequency.exponentialRampToValueAtTime(base * .9, t0 + .09); og.gain.setValueAtTime(0, t0); og.gain.linearRampToValueAtTime(.05, t0 + .01); og.gain.linearRampToValueAtTime(0, t0 + .09); o.connect(og).connect(out); o.start(t0); o.stop(t0 + .1); } } }
  src.connect(f).connect(g).connect(out); src.start(0); src.stop(len);
}

async function render(T, len, opts) {
  opts = opts || {};
  len = Math.max(3, len);
  const C = compose(T, len), sr = opts.sr || SR;
  const ctx = new OfflineAudioContext(2, Math.ceil(len * sr), sr), I = inst(ctx);
  const master = ctx.createGain(), comp = ctx.createDynamicsCompressor();
  comp.threshold.value = -16; comp.knee.value = 10; comp.ratio.value = 2.6; comp.attack.value = .012; comp.release.value = .25;
  const fadeIn = opts.fadeIn != null ? opts.fadeIn : 1, fadeOut = opts.fadeOut != null ? opts.fadeOut : 2;
  master.gain.setValueAtTime(fadeIn ? 0 : 1, 0); if (fadeIn) master.gain.linearRampToValueAtTime(1, fadeIn);
  master.gain.setValueAtTime(1, Math.max(fadeIn, len - fadeOut)); master.gain.linearRampToValueAtTime(0, len);
  comp.connect(master).connect(ctx.destination);
  const rev = ctx.createConvolver(); rev.buffer = impulse(ctx, T.rev || 2.2, .6); const wet = ctx.createGain(); wet.gain.value = T.wet != null ? T.wet : .7; rev.connect(wet).connect(comp);
  const pump = ctx.createGain(); pump.connect(comp); // pads/comps of pumping tracks go through here
  const buses = {};
  const bus = (i, role) => { const k = i + '|' + role; if (buses[k]) return buses[k]; const mx = MIX[i] || [.8, .3], g = ctx.createGain(); g.gain.value = mx[0] * (ROLEGAIN[role] || .8) * ((T.mix && T.mix[role]) || 1); const p = ctx.createStereoPanner(); p.pan.value = PAN[role] || 0; g.connect(p); const dest = T.pump && (role === 'pad' || role === 'comp' || role === 'arp') ? pump : comp; p.connect(dest); const s = ctx.createGain(); s.gain.value = mx[1]; p.connect(s).connect(rev); if (i === 'guitar' || i === 'steel') { const lpf = ctx.createBiquadFilter(); lpf.type = 'lowpass'; lpf.frequency.value = 5200; g.disconnect(); g.connect(lpf).connect(p); } buses[k] = g; return g; };
  const kitBuf = {};
  for (const e of C.ev) {
    if (e.i === 'kit') { const b = kitBuf[e.s] || (kitBuf[e.s] = mkBuf(ctx, drum(e.s))); const s = ctx.createBufferSource(); s.buffer = b; const g = ctx.createGain(); g.gain.value = e.v * (KITLEV[e.s] || .5); s.connect(g).connect(bus('kit', e.role)); s.start(Math.max(0, e.t)); continue; }
    if (e.i === 'pump') { pump.gain.setValueAtTime(.35, e.t); pump.gain.linearRampToValueAtTime(1, e.t + C.spb * .7); continue; }
    if (e.i === 'tex') { texture(ctx, bus('tex', 'tex'), e.s, len, hash(T.id + e.s)); continue; }
    const fn = I[e.i] || I.piano;
    if (Array.isArray(e.m) && !['pad', 'warmpad', 'choir'].includes(e.i)) { e.m.forEach(m => fn(bus(e.i, e.role), { ...e, m, v: e.v * .8 })); continue; }
    fn(bus(e.i, e.role), { ...e, t: Math.max(0, e.t) });
  }
  const buf = await ctx.startRendering();
  // loudness: same level for every track, gentle peak limit
  const L = buf.getChannelData(0), R = buf.getChannelData(1), a = Math.floor(Math.min(len * .15, 2) * sr), z = Math.floor((len - Math.min(len * .15, 2.5)) * sr);
  let s = 0, n = 0; for (let i = a; i < z; i += 4) { s += L[i] * L[i] + R[i] * R[i]; n += 2; }
  const target = opts.rms || .13, rms = Math.sqrt(s / Math.max(1, n)) || 1e-4, k = Math.min(8, target / rms);
  // lift passages that would be too quiet on a phone speaker (max +8 dB), keep the build-up shape above that
  const W = Math.floor(sr / 2), nw = Math.ceil(L.length / W), gw = new Float32Array(nw).fill(1), floor = target * .5;
  const w0 = Math.ceil(fadeIn * 2), w1 = Math.floor((len - fadeOut - C.tail) * 2);
  for (let w = w0; w < Math.min(nw, w1); w++) { let q = 0; for (let i = w * W; i < Math.min(L.length, (w + 1) * W); i += 2) q += L[i] * L[i] + R[i] * R[i]; const r2 = Math.sqrt(q / W) * k; gw[w] = clamp(floor / Math.max(r2, 1e-4), 1, 2.5); }
  for (let w = 0; w < Math.min(w0, nw); w++) gw[w] = gw[Math.min(w0, nw - 1)];
  const gs = gw.map((_, w) => (gw[Math.max(0, w - 1)] + gw[w] * 2 + gw[Math.min(nw - 1, w + 1)]) / 4);
  for (const ch of [L, R]) for (let i = 0; i < ch.length; i++) { const f = i / W - .5, a0 = Math.max(0, Math.floor(f)), a1 = Math.min(nw - 1, a0 + 1), u = clamp(f - a0, 0, 1); let x = ch[i] * k * (gs[a0] * (1 - u) + gs[a1] * u); const ax = Math.abs(x); if (ax > .85) x = Math.sign(x) * (.85 + .15 * Math.tanh((ax - .85) / .15)); ch[i] = x; }
  buf.compose = C;
  return buf;
}

/* ---------- speech finder (for ducking music under people talking) ---------- */
function fft(re, im) {
  const n = re.length; for (let i = 1, j = 0; i < n; i++) { let bit = n >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
  for (let len = 2; len <= n; len <<= 1) { const ang = -2 * Math.PI / len, wr = Math.cos(ang), wi = Math.sin(ang); for (let i = 0; i < n; i += len) { let cr = 1, ci = 0; for (let j = 0; j < len / 2; j++) { const a = i + j, b = a + len / 2, tr = re[b] * cr - im[b] * ci, ti = re[b] * ci + im[b] * cr; re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti; const nr = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = nr; } } }
}
function speech(buf) {
  const sr = buf.sampleRate, step = Math.max(1, Math.round(sr / 16000)), fs = sr / step, chs = [];
  for (let c = 0; c < buf.numberOfChannels; c++) chs.push(buf.getChannelData(c));
  const n = Math.floor(chs[0].length / step), x = new Float32Array(n);
  for (let i = 0; i < n; i++) { let v = 0; for (const ch of chs) for (let k = 0; k < step; k++) v += ch[i * step + k] || 0; x[i] = v / (chs.length * step); }
  const W = 512, H = 256, fr = [], re = new Float32Array(W), im = new Float32Array(W);
  const bin = f => Math.round(f / fs * W), k0 = bin(300), k1 = bin(3400); let m1 = null, m2 = null;
  for (let s = 0; s + W <= n; s += H) {
    for (let i = 0; i < W; i++) { const w = .5 - .5 * Math.cos(2 * Math.PI * i / W); re[i] = x[s + i] * w; im[i] = 0; }
    fft(re, im); let tot = 1e-12, sp = 1e-12, lg = 0, ar = 0, cnt = 0; const mg = new Float32Array(k1 - k0 + 1);
    for (let k = 1; k < W / 2; k++) { const p = re[k] * re[k] + im[k] * im[k]; tot += p; if (k >= k0 && k <= k1) { sp += p; lg += Math.log(p + 1e-12); ar += p; cnt++; mg[k - k0] = Math.sqrt(p); } }
    const flat = Math.exp(lg / cnt) / (ar / cnt + 1e-12);
    let sim = 1; if (m2) { let a = 0, b = 0, c = 0; for (let k = 0; k < mg.length; k++) { a += mg[k] * m2[k]; b += mg[k] * mg[k]; c += m2[k] * m2[k]; } sim = a / Math.sqrt(b * c + 1e-20); }
    m2 = m1; m1 = mg;
    fr.push({ t: (s + W / 2) / fs, db: 10 * Math.log10(tot / W), ratio: sp / tot, flat, sim });
  }
  if (!fr.length) return [];
  const sorted = fr.map(f => f.db).sort((a, b) => a - b), floor = sorted[Math.floor(sorted.length * .15)];
  const cand = fr.map(f => f.db > floor + 9 && f.ratio > .5 && f.flat < .42 && f.db > -62);
  // speech rises and falls with syllables: needs level movement within ~0.5 s windows
  const hop = H / fs, win = Math.max(3, Math.round(.5 / hop)), sw = Math.max(2, Math.round(.3 / hop)), on = new Array(fr.length).fill(false);
  for (let i = 0; i < fr.length; i++) {
    const a = Math.max(0, i - win), b = Math.min(fr.length, i + win); let c = 0, m = 0, q2 = 0, ch = 0;
    for (let j = a; j < b; j++) { c += cand[j] ? 1 : 0; m += fr[j].db; q2 += fr[j].db * fr[j].db; }
    const a2 = Math.max(0, i - sw), b2 = Math.min(fr.length, i + sw + 1); for (let j = a2; j < b2; j++) ch += fr[j].sim < .8 ? 1 : 0;
    const k = b - a, sd = Math.sqrt(Math.max(0, q2 / k - (m / k) * (m / k)));
    on[i] = cand[i] && c / k > .35 && sd > 3.5 && ch / (b2 - a2) > .5;
  }
  const out = []; let st = -1;
  for (let i = 0; i <= on.length; i++) { const v = i < on.length && on[i]; if (v && st < 0) st = i; if (!v && st >= 0) { out.push([Math.max(0, fr[st].t - .1), fr[i - 1].t + .35]); st = -1; } }
  const merged = []; for (const s of out) { const p = merged[merged.length - 1]; if (p && s[0] - p[1] < .35) p[1] = s[1]; else merged.push(s); }
  return merged.filter(s => s[1] - s[0] >= .35);
}

window.PHJMusic = { render, compose, natural, speech, version: 1 };
})();
