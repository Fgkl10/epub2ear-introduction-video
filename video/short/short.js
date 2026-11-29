// Builds a short cut from window.CUT and exposes seek(t) and TIMELINE.
//
// Every bit of motion is a Web Animation created here, paused, with its delay in seconds of the cut: seek(t) sets them
// all to t, so a frame is a pure function of t (no requestAnimationFrame, no <video>). Times are in beats of CUT.bpm, so
// every cut lands on the beat. Each visual hit registers a sound cue (TIMELINE.cues) that sound.py turns into an effect,
// so picture and sound come from the same numbers. check() warns when a line isn't on screen long enough to read.
'use strict';
const CUT = window.CUT;
const B = 60 / CUT.bpm;
const ZH = CUT.lang === 'zh';
document.body.classList.toggle('zh', ZH);
const stage = document.getElementById('stage');
const cam = document.getElementById('cam');
const ANIMS = [], UPD = [], CUES = [], WARN = [], SCENES = [];
let T0 = 0;
const at = b => T0 + b * B;
const still = k => (window.STILLS || '') + CUT.lang + '-' + k + '.png';
const EXPO = 'cubic-bezier(.16,1,.3,1)', SNAP = 'cubic-bezier(.1,.9,.2,1)', BACK = 'cubic-bezier(.34,1.5,.64,1)';

function el(parent, cls, text, style) {
  const e = document.createElement('div');
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  if (style) Object.assign(e.style, style);
  parent.appendChild(e);
  return e;
}
function A(e, frames, t, dur, o = {}) {
  const a = e.animate(frames, {
    delay: t * 1000, duration: Math.max(1, dur * 1000), fill: o.fill || 'both', easing: o.ease || EXPO,
    iterations: o.iter || 1, direction: o.dir || 'normal', composite: o.comp || 'replace',
  });
  a.pause();
  ANIMS.push(a);
  return a;
}
const cue = (t, k, x = {}) => CUES.push(Object.assign({ t: +t.toFixed(4), k }, x));

function need(text) {
  const cjk = (text.match(/[㐀-鿿]/g) || []).length;
  const words = (text.replace(/[㐀-鿿]/g, ' ').match(/[A-Za-z0-9%+.#]+/g) || []).length;
  return 0.4 + 0.25 * (words + cjk / 4.5);
}
function check(text, a, b) {
  const n = need(text);
  if (b - a < n - 1e-3) WARN.push(`"${text}" is on screen ${(b - a).toFixed(2)} s, needs ${n.toFixed(2)} s`);
}

// ------------------------------------------------------------------ effects
function shake(t, amp = 14, dur = .32) {
  const k = [];
  const n = 9;
  for (let i = 0; i <= n; i++) {
    const f = (1 - i / n) ** 2 * amp;
    k.push({ transform: `translate(${(i % 2 ? 1 : -1) * f * (.7 + .3 * Math.sin(i * 2.3))}px, ${((i % 3) - 1) * f * .6}px)` });
  }
  A(cam, k, t, dur, { fill: 'none', ease: 'linear', comp: 'add' });
}
const flashEl = document.getElementById('flash');
function flash(t, a = .5, d = .35) { A(flashEl, [{ opacity: a }, { opacity: 0 }], t, d, { fill: 'none', ease: 'ease-out' }); }

function split(e, text) {
  // one span per character; Latin words (and a CJK character with its punctuation) are kept together in a nowrap box,
  // so lines break between words and never before a comma or full stop
  e.textContent = '';
  const out = [];
  for (const part of text.match(/[A-Za-z0-9'’.,;:!?%+\-…“”"]+|[“「（]?.[，。、；：？！”」）…]*/gu) || []) {
    const box = part.length > 1 ? document.createElement('span') : e;
    if (box !== e) { box.style.whiteSpace = 'nowrap'; box.style.display = 'inline-block'; e.appendChild(box); }
    for (const c of part) {
      const s = document.createElement('span');
      s.className = 'ch';
      s.textContent = c;
      box.appendChild(s);
      out.push(s);
    }
  }
  return out;
}
function charsIn(spans, t, o = {}) {
  const st = o.stagger ?? .022;
  spans.forEach((s, i) => A(s, [
    { opacity: 0, transform: `translateY(${o.y ?? .55}em) rotate(${o.rot ?? 0}deg) scale(${o.s ?? 1})`, filter: `blur(${o.blur ?? 8}px)` },
    { opacity: 1, transform: 'none', filter: 'blur(0px)' }], t + i * st, o.dur ?? .42, { ease: EXPO }));
}
function slam(e, t, o = {}) {
  A(e, [{ opacity: 0, transform: `scale(${o.from ?? 1.5})`, filter: 'blur(16px)' },
        { opacity: 1, transform: 'scale(1)', filter: 'blur(0px)' }], t, o.d ?? .2, { ease: SNAP });
  if (o.amp !== 0) shake(t, o.amp ?? 12);
  if (o.sfx !== null) cue(t, o.sfx || 'hit');
}
function rise(e, t, o = {}) {
  A(e, [{ opacity: 0, transform: `translateY(${o.y ?? 40}px)`, filter: 'blur(10px)' },
        { opacity: 1, transform: 'none', filter: 'blur(0px)' }], t, o.d ?? .45, { ease: EXPO });
  if (o.sfx) cue(t, o.sfx);
}
function out(e, t, d = .14) {
  A(e, [{ opacity: 1, filter: 'blur(0px)' }, { opacity: 0, filter: 'blur(10px)' }], t - d, d, { fill: 'forwards', ease: 'ease-in' });
}
function pulseBeats(from, to) {  // the background breathes with the kick
  const bg = document.getElementById('bg');
  for (let t = from; t < to - 1e-6; t += B)
    A(bg, [{ transform: 'scale(1.035)', filter: 'brightness(1.25)' }, { transform: 'scale(1)', filter: 'brightness(1)' }], t, B * .9, { fill: 'none', ease: 'ease-out' });
}

// ------------------------------------------------------------------ pieces
const ICON = {
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  clean: '<svg viewBox="0 0 48 48" fill="none" stroke="#7cc4ff" stroke-width="3" stroke-linejoin="round"><path d="M22 6l3.5 10.5L36 20l-10.5 3.5L22 34l-3.5-10.5L8 20l10.5-3.5z"/><path d="M37 30l1.6 4.4L43 36l-4.4 1.6L37 42l-1.6-4.4L31 36l4.4-1.6z"/></svg>',
  review: '<svg viewBox="0 0 48 48" fill="none" stroke="#7cc4ff" stroke-width="3"><path d="M3 24s8-13 21-13 21 13 21 13-8 13-21 13S3 24 3 24z"/><circle cx="24" cy="24" r="6.5"/></svg>',
  speak: '<svg viewBox="0 0 48 48" fill="#7cc4ff"><rect x="5" y="19" width="4.5" height="10" rx="2.2"/><rect x="13" y="12" width="4.5" height="24" rx="2.2"/><rect x="21" y="6" width="4.5" height="36" rx="2.2"/><rect x="29" y="14" width="4.5" height="20" rx="2.2"/><rect x="37" y="9" width="4.5" height="30" rx="2.2"/></svg>',
  listen: '<svg viewBox="0 0 48 48" fill="none" stroke="#7cc4ff" stroke-width="3.2" stroke-linecap="round"><path d="M8 30v-6a16 16 0 0132 0v6"/><rect x="6" y="28" width="9" height="13" rx="3" fill="#7cc4ff"/><rect x="33" y="28" width="9" height="13" rx="3" fill="#7cc4ff"/></svg>',
  speaker: '<svg viewBox="0 0 24 24" width="26" height="26" fill="#ff4d5e"><path d="M3 9v6h4l5 4V5L7 9H3z"/><path d="M15.5 8.5a5 5 0 010 7M18 6a8.5 8.5 0 010 12" stroke="#ff4d5e" stroke-width="2" fill="none" stroke-linecap="round"/></svg>',
};

function phone(parent, keys, { x, y, h }) {
  const w = Math.round(h * 1080 / 2400) + 28;
  const wrap = el(parent, 'phwrap', null, { left: x + 'px', top: y + 'px' });
  const body = el(wrap, 'phone', null, { width: w + 'px', height: (h + 28) + 'px' });
  const scr = el(body, 'screen');
  const imgs = keys.map(k => {
    const im = document.createElement('img');
    im.src = still(k);
    scr.appendChild(im);
    return im;
  });
  el(scr, 'glare');
  return { wrap, body, scr, imgs };
}
const swap = (img, t) => A(img, [{ opacity: 0 }, { opacity: 1 }], t, .08, { ease: 'linear' });

function logo(parent, cls) {
  const e = el(parent, 'logo ' + cls);
  return [...'epub2ear'].map(c => {
    const s = document.createElement('span');
    s.className = 'ch' + (c === '2' ? ' two' : '');
    s.textContent = c;
    e.appendChild(s);
    return s;
  });
}

// ------------------------------------------------------------------ scenes
function scene(s) {
  const e = el(stage, 'scene ' + s.type);
  SCENES.push({ type: s.type, start: T0, end: T0 + s.beats * B, beats: s.beats, el: e });
  return e;
}
const end = s => at(s.beats);
const GROOVE = new Set(['logo', 'pipeline', 'local', 'nos', 'formats', 'phonefeat', 'android', 'langs', 'stamps']);

const BUILD = {
  hook(s) {
    const sc = scene(s);
    const t1 = el(el(sc, 'center'), 'mega', s.l1);
    slam(t1, at(0), { from: 1.7 }); out(t1, at(2)); check(s.l1, at(0), at(2));
    const t2 = el(el(sc, 'center'), 'mega grad', s.l2);
    slam(t2, at(2), { from: .55 }); out(t2, at(4)); check(s.l2, at(2), at(4));

    const p = phone(sc, s.phones, { x: 1150, y: 96, h: 860 });
    A(p.body, [{ opacity: 0, transform: 'translateX(700px) rotateY(-70deg) rotateZ(12deg)' },
               { opacity: 1, transform: 'rotateY(-20deg) rotateX(5deg) rotateZ(-3deg)' }], at(4), .75);
    A(p.wrap, [{ transform: 'translateY(10px)' }, { transform: 'translateY(-26px)' }], at(4), (s.beats - 4) * B, { ease: 'ease-in-out' });
    cue(at(4), 'whoosh');
    swap(p.imgs[1], at(8)); cue(at(8), 'tick');

    const side = el(sc, 'side', null, { left: '150px', top: '330px' });
    s.side.forEach((line, i) => {
      const t = at(s.sideAt[i]);
      const hl = line.startsWith('~');
      const text = hl ? line.slice(1) : line;
      const row = el(side, 'mid');
      const target = hl ? el(row, 'hl') : row;
      if (hl) {
        const bar = el(target, 'bar');
        A(bar, [{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], t + .12, .35);
      }
      const span = hl ? el(target, '') : target;
      charsIn(split(span, text), t, { stagger: ZH ? .04 : .02 });
      cue(t, hl ? 'pop' : 'tick');
      check(text, t, end(s));
    });
  },

  problem(s) {
    const sc = scene(s);
    el(sc, 'redglow');
    const pw = el(sc, 'pagewrap');
    const pg = el(pw, 'page' + (ZH ? ' zh' : ''));
    const C = {};
    C.hdr = el(pg, 'hdr clut', s.page.header);
    s.page.body.forEach(par => {
      const p = el(pg, 'para');
      par.forEach((seg, i) => {
        if (i % 2) {
          const sup = document.createElement('sup');
          sup.className = 'clut';
          sup.textContent = seg;
          p.appendChild(sup);
          C.note = sup;
        } else p.appendChild(document.createTextNode(seg));
      });
    });
    C.foot = el(pg, 'foot clut', s.page.foot);
    C.num = el(pg, 'num clut', s.page.num);
    A(pw, [{ opacity: 0, transform: 'translateY(220px) rotate(-7deg)' }, { opacity: 1, transform: 'none' }], at(0), .6);
    cue(at(0), 'whoosh');

    const ttl = el(sc, 'ptitle');
    s.title.forEach((line, i) => {
      const r = el(ttl, 'mid' + (i === s.title.length - 1 ? ' red' : ''));
      charsIn(split(r, line), at(.5 + i), { stagger: ZH ? .045 : .02 });
      cue(at(.5 + i), 'tick');
      check(line, at(.5 + i), end(s));
    });

    s.clutter.forEach((c, i) => {
      const t = at(c.at);
      const target = C[c.id];
      A(target, [{ background: 'rgba(255,77,94,0)', boxShadow: '0 0 0 0 rgba(255,77,94,0)' },
                 { background: 'rgba(255,77,94,.2)', boxShadow: '0 0 0 4px #ff4d5e' }], t, .1, { ease: 'linear' });
      const tag = el(target, 'tag', c.tag, c.pos);
      A(tag, [{ opacity: 0, transform: 'scale(.4) rotate(-10deg)' }, { opacity: 1, transform: `rotate(${c.rot || -3}deg)` }], t + .05, .3, { ease: BACK });
      A(pg, [{ transform: 'rotateY(9deg) rotateZ(-1.5deg) translateX(-10px) skewX(-4deg)', filter: 'drop-shadow(10px 0 0 rgba(255,40,80,.75)) drop-shadow(-10px 0 0 rgba(0,210,255,.75))' },
             { transform: 'rotateY(9deg) rotateZ(-1.5deg)', filter: 'none' }], t, .16, { fill: 'none', ease: 'steps(4)' });
      shake(t, 8, .22);
      cue(t, 'glitch', { i });
      check(c.tag, t, end(s));
    });

    // what the speech engine actually says, typed out
    const bt = at(s.bubbleAt);
    const bub = el(sc, 'bubble');
    const who = el(bub, 'who');
    who.innerHTML = ICON.speaker + '<span>' + s.bubbleWho + '</span>';
    const body = el(bub, '');
    const chars = [];
    s.bubble.forEach(seg => {
      const bad = seg.startsWith('*');
      const sp = document.createElement('span');
      if (bad) sp.className = 'bad';
      body.appendChild(sp);
      chars.push(...split(sp, bad ? seg.slice(1) : seg));
    });
    A(bub, [{ opacity: 0, transform: 'translateY(30px) scale(.94)' }, { opacity: 1, transform: 'none' }], bt, .35, { ease: BACK });
    cue(bt, 'pop');
    const typeDur = Math.min(1.5, chars.length * .028);
    chars.forEach((c, i) => {
      const t = bt + .25 + typeDur * i / chars.length;
      A(c, [{ opacity: 0 }, { opacity: 1 }], t, .01, { ease: 'linear' });
      if (i % 3 === 0 && c.textContent.trim()) cue(t, 'type');
    });
    check(s.bubble.join('').replace(/\*/g, ''), bt + .25, at(s.beats - .5));  // on screen until the blackout

    // breaks down into the drop: glitch, then half a beat of black
    const g = at(s.beats - 1.5);
    A(sc, [{ filter: 'drop-shadow(18px 0 0 rgba(255,40,80,.8)) drop-shadow(-18px 0 0 rgba(0,210,255,.8))', transform: 'translateX(-14px) skewX(-6deg)' },
           { filter: 'none', transform: 'translateX(10px)' }, { filter: 'drop-shadow(12px 0 0 rgba(255,40,80,.8))', transform: 'scale(1.03)' },
           { filter: 'none', transform: 'none' }], g, B, { fill: 'none', ease: 'steps(6)' });
    shake(g, 18, B);
    cue(g, 'glitch', { big: 1 });
    A(sc, [{ opacity: 1 }, { opacity: 0 }], at(s.beats - .5), .06, { fill: 'forwards', ease: 'linear' });
    cue(at(s.beats - 4), 'riser', { dur: 3.5 * B });
    cue(at(s.beats - .5), 'gap', { dur: .5 * B });
  },

  logo(s) {
    const sc = scene(s);
    const rays = el(sc, 'rays');
    A(rays, [{ transform: 'rotate(0deg)', opacity: 0 }, { transform: 'rotate(10deg)', opacity: 1, offset: .08 }, { transform: 'rotate(45deg)', opacity: 1 }], at(0), s.beats * B, { ease: 'linear' });
    const ring = el(sc, 'ring');
    A(ring, [{ transform: 'translate(-50%,-50%) scale(.15)', opacity: 1 }, { transform: 'translate(-50%,-50%) scale(3.4)', opacity: 0 }], at(0), 1.0);
    const ring2 = el(sc, 'ring');
    A(ring2, [{ transform: 'translate(-50%,-50%) scale(.15)', opacity: .7 }, { transform: 'translate(-50%,-50%) scale(2.4)', opacity: 0 }], at(0) + .12, 1.0);
    const grp = el(el(sc, 'center'), 'logogrp');
    const row = el(grp, '', null, { position: 'relative' });
    logo(row, 'xl').forEach((c, i) =>
      A(c, [{ opacity: 0, transform: 'translateY(.35em) scale(2.2)', filter: 'blur(22px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], at(0) + i * .03, .4));
    const sw = el(row, 'logo xl logosweep', 'epub2ear');
    A(sw, [{ backgroundPosition: '120% 0' }, { backgroundPosition: '-20% 0' }], at(2), .8, { ease: 'ease-in-out' });
    A(grp, [{ transform: 'scale(1)' }, { transform: 'scale(1.07)' }], at(0), s.beats * B, { ease: 'linear' });
    flash(at(0), .7, .3);
    shake(at(0), 30, .6);
    cue(at(0), 'boom');
    cue(at(2), 'shimmer');
    const tag = el(grp, 'tagline');
    charsIn(split(tag, s.tag), at(3), { stagger: ZH ? .03 : .012, y: .4 });
    cue(at(3), 'whoosh_s');
    check(s.tag, at(3), end(s));
  },

  pipeline(s) {
    const sc = scene(s);
    const row = el(sc, '');
    const X0 = 150, STEP = 440;
    s.nodes.forEach((n, i) => {
      const t = at(n.at);
      const nd = el(row, 'node', null, { left: X0 + i * STEP + 'px' });
      nd.innerHTML = ICON[n.icon];
      el(nd, 'lbl', n.label);
      el(nd, 's', n.sub);
      A(nd, [{ opacity: 0, transform: 'translateY(60px) scale(.7)' }, { opacity: 1, transform: 'none' }], t, .4, { ease: BACK });
      A(nd, [{ borderColor: '#4f8cff', boxShadow: '0 0 0 6px rgba(79,140,255,.35), 0 30px 80px rgba(0,0,0,.45)' },
             { borderColor: '#2b3440', boxShadow: '0 30px 80px rgba(0,0,0,.45)' }], t, B * 1.6, { fill: 'none', ease: 'ease-out' });
      cue(t, 'pop', { i });
      check(n.label + ' ' + n.sub, t, at(s.outAt));
      if (i) {
        const w = el(row, 'wire', null, { left: X0 + (i - 1) * STEP + 320 + 'px', width: STEP - 320 + 'px' });
        A(w, [{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], t - .22, .22, { ease: 'ease-out' });
        A(w, [{ backgroundPosition: '0 0' }, { backgroundPosition: '60px 0' }], 0, .5, { iter: Infinity, ease: 'linear' });
      }
    });
    A(row, [{ opacity: 1, transform: 'none', filter: 'blur(0px)' }, { opacity: 0, transform: 'translateY(-90px) scale(.92)', filter: 'blur(12px)' }],
      at(s.outAt) - .22, .22, { fill: 'forwards', ease: 'ease-in' });

    // before / after
    const t = at(s.outAt);
    const mk = (left, label, dot, keys, ry) => {
      const wrap = el(sc, '', null, { position: 'absolute', inset: '0', perspective: '2000px' });
      const w = el(wrap, 'win', null, { left: left + 'px' });
      const bar = el(w, 'bar');
      bar.innerHTML = '<i></i><i></i><i></i>';
      const lb = el(bar, '', null, { display: 'flex', alignItems: 'center', gap: '10px', marginLeft: '14px', fontSize: '28px', fontWeight: 800 });
      lb.innerHTML = `<b style="width:14px;height:14px;border-radius:50%;background:${dot}"></b>`;
      lb.appendChild(document.createTextNode(label));
      const pic = el(w, 'pic');
      const imgs = keys.map(k => { const im = document.createElement('img'); im.src = still(k); pic.appendChild(im); return im; });
      A(w, [{ opacity: 0, transform: `translateX(${ry > 0 ? -500 : 500}px) rotateY(${ry * 3}deg)` }, { opacity: 1, transform: `rotateY(${ry}deg)` }], t, .55);
      return { w, pic, imgs };
    };
    mk(120, s.before, '#ff4d5e', ['before'], 12);
    const R = mk(1000, s.after, '#3ecf8e', ['before', 'after'], -12);
    cue(t, 'whoosh');
    const sw0 = at(s.scanAt), swd = 2 * B;
    A(R.imgs[1], [{ clipPath: 'inset(0 100% 0 0)' }, { clipPath: 'inset(0 0% 0 0)' }], sw0, swd, { ease: 'ease-in-out' });
    const bar = el(R.w, 'scanbar');
    A(bar, [{ left: '0%', opacity: 1 }, { left: '100%', opacity: 1, offset: .97 }, { left: '100%', opacity: 0 }], sw0, swd, { ease: 'ease-in-out' });
    cue(sw0, 'scan', { dur: swd });
    check(s.before + s.after, t, end(s));
    const chips = el(sc, 'chips');
    s.ticks.forEach((c, i) => {
      const ch = el(chips, 'chip ok', c);
      const tc = at(s.ticksAt) + i * B / 2;
      A(ch, [{ opacity: 0, transform: 'translateY(30px) scale(.8)' }, { opacity: 1, transform: 'none' }], tc, .3, { ease: BACK });
      cue(tc, 'tick', { i });
    });
    check(s.ticks.join(' '), at(s.ticksAt), end(s));
  },

  local(s) {
    const sc = scene(s);
    const c = el(el(sc, 'center'), 'mega');
    const num = el(c, 'grad', '100%', { display: 'inline-block' });
    c.appendChild(document.createTextNode(ZH ? ' ' : ' '));
    const w = el(c, '', s.word, { display: 'inline-block' });
    const t = at(0);
    UPD.push(tt => { num.textContent = Math.round(100 * Math.min(1, Math.max(0, (tt - t) / .35))) + '%'; });
    slam(num, t, { from: .6 });
    A(w, [{ opacity: 0, transform: 'translateX(80px)', filter: 'blur(12px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], t + .1, .3);
    check('100% ' + s.word, t, end(s));
  },

  nos(s) {
    const sc = scene(s);
    const box = el(el(sc, 'center'), 'nos');
    s.lines.forEach(([no, rest], i) => {
      const r = el(box, 'big');
      el(r, 'red', no, { display: 'inline' });
      r.appendChild(document.createTextNode(ZH ? '' : ' '));
      r.appendChild(document.createTextNode(rest));
      const t = at(i);
      A(r, [{ opacity: 0, transform: 'translateX(-120px) skewX(-12deg)', filter: 'blur(14px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], t, .22, { ease: SNAP });
      shake(t, 10);
      cue(t, 'hit', { i });
      check(no + ' ' + rest, t, end(s));
    });
  },

  formats(s) {
    const sc = scene(s);
    const c = el(sc, 'center');
    const col = el(c, '', null, { display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '64px' });
    const files = el(col, 'files');
    const colors = ['#4f8cff', '#ff4d5e', '#3ecf8e'];
    s.files.forEach((f, i) => {
      const fe = el(files, 'file');
      fe.style.setProperty('--c', colors[i % 3]);
      const b = document.createElement('b');
      b.textContent = f;
      fe.appendChild(b);
      const t = at(i * .5);
      A(fe, [{ opacity: 0, transform: 'translateY(-420px) rotate(-14deg)' }, { opacity: 1, transform: `rotate(${(i - 1) * 4}deg)` }], t, .38, { ease: BACK });
      cue(t + .12, 'thud', { i });
      shake(t + .12, 7, .2);
    });
    const sub = el(col, 'mid', null, { fontSize: '64px' });
    sub.innerHTML = s.sub;
    rise(sub, at(s.subAt), { sfx: 'whoosh_s' });
    check(sub.textContent, at(s.subAt), end(s));
  },

  phonefeat(s) {
    const sc = scene(s);
    const p = phone(sc, s.items.map(x => x.still), { x: 300, y: 96, h: 860 });
    A(p.body, [{ opacity: 0, transform: 'translateX(-600px) rotateY(70deg) rotateZ(-10deg)' }, { opacity: 1, transform: 'rotateY(18deg) rotateX(4deg) rotateZ(2deg)' }], at(0), .7);
    A(p.wrap, [{ transform: 'translateY(16px)' }, { transform: 'translateY(-22px)' }], at(0), s.beats * B, { ease: 'ease-in-out' });
    cue(at(0), 'whoosh');
    const list = el(sc, 'flist');
    let prev = null;
    s.items.forEach((it, i) => {
      const t = at(it.at);
      if (i) { swap(p.imgs[i], t); flashScreen(p.scr, t); }
      const ln = el(list, 'fline');
      const ck = el(ln, 'ck');
      ck.innerHTML = ICON.check;
      const tx = el(ln, '');
      charsIn(split(tx, it.text), t + .05, { stagger: ZH ? .035 : .015 });
      A(ck, [{ opacity: 0, transform: 'scale(0) rotate(-90deg)' }, { opacity: 1, transform: 'none' }], t, .35, { ease: BACK });
      cue(t, 'pop', { i });
      if (prev) A(prev, [{ opacity: 1 }, { opacity: .38 }], t, .25, { fill: 'forwards' });
      prev = ln;
      check(it.text, t, end(s));
      if (it.tap) {
        const rp = el(p.scr, 'ripple', null, { left: it.tap[0] + '%', top: it.tap[1] + '%' });
        A(rp, [{ opacity: 1, transform: 'scale(.2)' }, { opacity: 0, transform: 'scale(1.6)' }], t - .25, .55, { fill: 'none', ease: 'ease-out' });
        cue(t - .25, 'tap');
      }
    });
  },

  android(s) {
    const sc = scene(s);
    const col = el(el(sc, 'center'), '', null, { display: 'flex', flexDirection: 'column', alignItems: 'center' });
    const lbl = el(col, 'mid', s.label, { color: 'var(--muted)', fontSize: '68px' });
    const big = el(col, 'mega grad', s.big, { fontSize: '300px' });
    const sub = el(col, 'mid', s.sub, { fontSize: '64px', marginTop: '20px' });
    rise(lbl, at(0));
    slam(big, at(0), { from: 1.8 });
    rise(sub, at(s.subAt), { sfx: 'whoosh_s' });
    check(s.label + ' ' + s.big, at(0), end(s));
    check(s.sub, at(s.subAt), end(s));
  },

  langs(s) {
    const sc = scene(s);
    const col = el(el(sc, 'center'), '', null, { display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '30px' });
    const row = el(col, 'big', null, { display: 'flex', gap: '50px', alignItems: 'center', fontSize: '170px' });
    const a = el(row, '', s.parts[0]);
    const plus = el(row, 'acc', '+');
    const b = el(row, '', s.parts[1]);
    A(a, [{ opacity: 0, transform: 'translateX(-500px)', filter: 'blur(20px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], at(0), .3, { ease: SNAP });
    A(b, [{ opacity: 0, transform: 'translateX(500px)', filter: 'blur(20px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], at(0), .3, { ease: SNAP });
    A(plus, [{ opacity: 0, transform: 'scale(0) rotate(-180deg)' }, { opacity: 1, transform: 'none' }], at(.5), .35, { ease: BACK });
    shake(at(0) + .25, 14);
    cue(at(0), 'whoosh_s');
    cue(at(0) + .25, 'hit');
    cue(at(.5), 'pop');
    check(s.parts.join(' + '), at(0), end(s));
    if (s.sub) {
      const sub = el(col, 'sub', s.sub, { fontSize: '56px' });
      rise(sub, at(1));
      check(s.sub, at(1), end(s));
    }
  },

  stamps(s) {
    const sc = scene(s);
    const row = el(sc, 'stamps');
    s.words.forEach((w, i) => {
      const st = el(row, 'stamp s' + (i + 1), w);
      const t = at(i);
      const r = [-4, 2, -2][i % 3];
      A(st, [{ opacity: 0, transform: `scale(2.4) rotate(${r - 14}deg)`, filter: 'blur(10px)' }, { opacity: 1, transform: `rotate(${r}deg)`, filter: 'blur(0px)' }], t, .17, { ease: SNAP });
      shake(t + .12, 16);
      cue(t + .12, 'thud', { i });
      check(w, t, end(s));
    });
  },

  cta(s) {
    const sc = scene(s);
    const col = el(sc, 'cta');
    const lg = el(col, '', null, { position: 'relative' });
    logo(lg, '').forEach((c, i) => A(c, [{ opacity: 0, transform: 'translateY(.3em)', filter: 'blur(14px)' }, { opacity: 1, transform: 'none', filter: 'blur(0px)' }], at(0) + i * .035, .5));
    lg.firstChild.style.fontSize = '190px';
    cue(at(0), 'hit', { soft: 1 });
    const url = el(col, 'url');
    const txt = el(url, '', '', { display: 'inline' });
    const caret = el(url, 'caret');
    A(caret, [{ opacity: 1 }, { opacity: 0 }], 0, .5, { iter: Infinity, ease: 'steps(1)', dir: 'alternate' });
    A(url, [{ opacity: 0, transform: 'scale(.9)' }, { opacity: 1, transform: 'none' }], at(1), .4, { ease: BACK });
    const t0 = at(1) + .2, dur = 1.3;
    UPD.push(t => { const n = Math.max(0, Math.min(s.url.length, Math.floor((t - t0) / dur * s.url.length))); txt.textContent = s.url.slice(0, n); });
    for (let i = 0; i < s.url.length; i++) cue(t0 + dur * i / s.url.length, 'type');
    cue(t0 + dur, 'tick');
    check(s.url, t0 + dur, end(s));
    const chips = el(col, 'chips');
    s.chips.forEach((c, i) => {
      const ch = el(chips, 'chip' + (i === 0 ? ' accent' : ''), c);
      const t = at(s.chipsAt) + i * B;
      A(ch, [{ opacity: 0, transform: 'translateY(40px) scale(.8)' }, { opacity: 1, transform: 'none' }], t, .35, { ease: BACK });
      cue(t, 'pop', { i });
      check(c, t, end(s));
    });
    if (s.credit) {  // always English, in both cuts
      const cr = el(col, 'credit', s.credit);
      rise(cr, at(s.creditAt));
      cue(at(s.creditAt), 'tick');
      check(s.credit, at(s.creditAt), end(s) - 1.1);
    }
    A(document.getElementById('fade'), [{ opacity: 0 }, { opacity: 1 }], end(s) - 1.1, 1.1, { ease: 'ease-in' });
  },
};

function flashScreen(scr, t) {
  const f = el(scr, '', null, { position: 'absolute', inset: '0', background: '#fff', opacity: 0 });
  A(f, [{ opacity: .8 }, { opacity: 0 }], t, .18, { fill: 'none', ease: 'ease-out' });
  cue(t, 'tick');
}

// ------------------------------------------------------------------ backdrop, build, seek
(function backdrop() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  const im = g.createImageData(256, 256);
  let seed = 7;
  for (let i = 0; i < im.data.length; i += 4) {
    seed = (seed * 16807) % 2147483647;
    const v = seed % 256;
    im.data[i] = im.data[i + 1] = im.data[i + 2] = v;
    im.data[i + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  const grain = document.getElementById('grain');
  grain.style.backgroundImage = `url(${c.toDataURL()})`;
  A(grain, [{ transform: 'translate(0,0)' }, { transform: 'translate(-97px,-61px)' }], 0, .4, { iter: Infinity, ease: 'steps(12)' });
  const bl = document.querySelectorAll('.blob');
  A(bl[0], [{ transform: 'translate(0,0)' }, { transform: 'translate(260px,180px)' }], 0, 9, { iter: Infinity, dir: 'alternate', ease: 'ease-in-out' });
  A(bl[1], [{ transform: 'translate(0,0)' }, { transform: 'translate(-300px,-140px)' }], 0, 11, { iter: Infinity, dir: 'alternate', ease: 'ease-in-out' });
  A(bl[2], [{ transform: 'translate(0,0) scale(1)' }, { transform: 'translate(-200px,120px) scale(1.3)' }], 0, 7, { iter: Infinity, dir: 'alternate', ease: 'ease-in-out' });
})();

for (const s of CUT.scenes) {
  if (!BUILD[s.type]) throw new Error('unknown scene type ' + s.type);
  BUILD[s.type](s);
  if (GROOVE.has(s.type)) pulseBeats(T0, T0 + s.beats * B);
  T0 += s.beats * B;
}

window.seek = t => {
  for (const s of SCENES) s.el.style.display = (t >= s.start - 1e-6 && t < s.end - 1e-6) ? 'block' : 'none';
  for (const a of ANIMS) a.currentTime = t * 1000;
  for (const u of UPD) u(t);
};
window.TIMELINE = {
  duration: T0, bpm: CUT.bpm,
  scenes: SCENES.map(({ type, start, end, beats }) => ({ type, start, end, beats })),
  cues: CUES.sort((a, b) => a.t - b.t), warnings: WARN,
};
seek(0);
