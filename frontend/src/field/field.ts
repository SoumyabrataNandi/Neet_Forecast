/** Draws the 180 answer-sheet bubbles (and a few hundred smaller ones) and blends them from one picture to the next. */
import { calm } from "../lib/motion";
import type { Subject } from "../lib/types";
import { locate, MAIN, rnd, type Dot, type Formation, type Scene, type Tone } from "./formations";

type Rgb = [number, number, number];
type Frame = { x: number; y: number; w: number; h: number };
export interface Options {
  /** bubbles in total; fewer are used on small screens */ count?: number;
  /** part of the canvas the picture fills, in CSS pixels */ frame?: (w: number, h: number) => Frame;
  /** shade bubbles under the pointer */ shade?: boolean;
  /** fly in from outside at the start */ enter?: boolean;
}
const TONES: Record<Tone, string> = { ink: "--b-ink", accent: "--b-accent", soft: "--b-soft", Physics: "--b-physics", Chemistry: "--b-chemistry", Biology: "--b-biology" };
const blank = (): Dot => ({ x: 0, y: 0, z: 0, r: 0, fill: 0, a: 0, tone: "ink" });
const mix = (a: number, b: number, t: number): number => a + (b - a) * t;
const smooth = (t: number): number => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);

export class Field {
  private readonly ctx: CanvasRenderingContext2D;
  private readonly host: HTMLElement;
  private n = 0; private w = 0; private h = 0; private frame: Frame = { x: 0, y: 0, w: 0, h: 0 };
  private from: Formation; private to: Formation; private goal = 1; private p = 1; private speed = 0;
  private scene: Scene = { w: 0, h: 0, n: 0, t: 0, turn: 0, subjects: Array.from({ length: MAIN }, (_, i): Subject => (i < 45 ? "Physics" : i < 90 ? "Chemistry" : "Biology")), share: 0.5, answered: 0, right: true };
  private aim = { share: 0.5, answered: 0, turn: 0 };
  private lit: Set<number> | null = null; private glow = new Float32Array(0); private dim = new Float32Array(0);
  private pointer = { x: -1e4, y: -1e4, active: false };
  private colors = {} as Record<Tone, Rgb>; private target = {} as Record<Tone, Rgb>;
  private raf = 0; private last = 0; private born = 0; private visible = true; private readonly stop = new AbortController();
  private readonly a = blank(); private readonly b = blank();

  constructor(private readonly canvas: HTMLCanvasElement, start: Formation, private readonly options: Options = {}) {
    const ctx = canvas.getContext("2d"); if (!ctx) throw new Error("No canvas");
    this.ctx = ctx; this.host = canvas.parentElement ?? document.body; this.from = this.to = start;
    this.resize(); this.recolor(true); this.born = options.enter && !calm() ? performance.now() : -1e5;
    new ResizeObserver(() => { this.resize(); this.kick(); }).observe(canvas);
    new IntersectionObserver(([e]) => { this.visible = !!e?.isIntersecting; this.kick(); }).observe(canvas);
    const signal = this.stop.signal;
    document.addEventListener("visibilitychange", () => this.kick(), { signal });
    document.addEventListener("themechange", () => { this.recolor(); this.kick(); }, { signal });
    if (options.shade && matchMedia("(hover:hover)").matches) {
      addEventListener("pointermove", e => { const r = canvas.getBoundingClientRect(); this.pointer = { x: e.clientX - r.left, y: e.clientY - r.top, active: true }; this.aim.turn = ((e.clientX / innerWidth) - 0.5) * 1.5; }, { signal, passive: true });
      document.documentElement.addEventListener("pointerleave", () => { this.pointer.active = false; }, { signal });
    }
    this.kick();
  }

  /** Scroll-driven: a picture, the next one, and how far between them (0 to 1). */
  blend(from: Formation, to: Formation, p: number): void {
    if (from !== this.from || to !== this.to) { // keep what is on screen when the pair moves on by one
      if (from === this.to) this.p = 0; else if (to === this.from) this.p = 1; else this.p = p;
      this.from = from; this.to = to;
    }
    this.goal = calm() ? Math.round(p) : p; this.speed = 0; this.kick();
  }
  /** Plays the change to a picture on its own. */
  play(to: Formation, seconds = 1.1): void {
    if (to === this.to) return;
    this.from = this.p > 0.5 ? this.to : this.from; this.to = to; this.p = 0; this.goal = 1; this.speed = 1 / seconds; if (calm()) this.p = 1; this.kick();
  }
  /** Throws the bubbles out and lets them settle again. */
  scatter(): void { if (!calm()) { this.born = performance.now(); this.kick(); } }
  set subjects(s: Subject[]) { this.scene.subjects = s; this.kick(); }
  set share(x: number) { this.aim.share = x; this.kick(); }
  answer(right: boolean | null): void { if (right !== null) this.scene.right = right; this.scene.answered = 0; this.aim.answered = right === null ? 0 : 1; this.kick(); }
  /** Keeps these question slots shaded and fades the rest. */
  highlight(slots: Set<number> | null): void { this.lit = slots; this.kick(); }

  /** Reads the colours of the current scene from CSS. */
  recolor(now = false): void {
    const probe = document.createElement("i"); probe.style.display = "none"; this.host.append(probe);
    const px = document.createElement("canvas"); px.width = px.height = 1; const c = px.getContext("2d", { willReadFrequently: true });
    for (const tone of Object.keys(TONES) as Tone[]) {
      probe.style.color = `var(${TONES[tone]})`; if (!c) continue;
      c.clearRect(0, 0, 1, 1); c.fillStyle = getComputedStyle(probe).color; c.fillRect(0, 0, 1, 1);
      const d = c.getImageData(0, 0, 1, 1).data; this.target[tone] = [d[0]!, d[1]!, d[2]!]; if (now || !this.colors[tone]) this.colors[tone] = [d[0]!, d[1]!, d[2]!];
    }
    probe.remove(); this.kick();
  }
  destroy(): void { this.stop.abort(); cancelAnimationFrame(this.raf); }

  private resize(): void {
    const r = this.canvas.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2); if (!r.width || !r.height) return;
    this.w = r.width; this.h = r.height; this.canvas.width = Math.round(r.width * dpr); this.canvas.height = Math.round(r.height * dpr); this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.frame = this.options.frame?.(r.width, r.height) ?? { x: 0, y: 0, w: r.width, h: r.height };
    const n = Math.round((this.options.count ?? 620) * (r.width < 700 ? 0.68 : 1));
    if (n !== this.n) { this.n = n; this.glow = new Float32Array(n); this.dim = new Float32Array(n).fill(1); }
    Object.assign(this.scene, { w: this.frame.w, h: this.frame.h, n });
  }
  private kick(): void { if (!this.raf && this.visible && !document.hidden) { this.last = performance.now(); this.raf = requestAnimationFrame(t => this.tick(t)); } }

  private tick(now: number): void {
    this.raf = 0; const dt = Math.min(0.05, (now - this.last) / 1000), still = calm(), s = this.scene, ease = still ? 1 : 1 - Math.exp(-dt * 9);
    this.last = now; if (!still) s.t += dt;
    this.p = this.speed ? Math.min(1, this.p + dt * this.speed) : mix(this.p, this.goal, ease); if (Math.abs(this.p - this.goal) < 0.0005) this.p = this.goal;
    s.share = mix(s.share, this.aim.share, ease); s.answered = still ? this.aim.answered : Math.min(this.aim.answered, s.answered + dt * 1.5); s.turn = mix(s.turn, this.aim.turn, still ? 0 : 1 - Math.exp(-dt * 3));
    for (const k of Object.keys(TONES) as Tone[]) for (let c = 0; c < 3; c++) this.colors[k][c] = mix(this.colors[k][c]!, this.target[k][c]!, still ? 1 : 1 - Math.exp(-dt * 7));
    this.draw(now, ease);
    if (!still && this.visible && !document.hidden) this.raf = requestAnimationFrame(t => this.tick(t));
  }

  private draw(now: number, ease: number): void {
    const { ctx, a, b, scene: s, frame: f } = this, cx = f.x + f.w / 2, cy = f.y + f.h / 2, age = (now - this.born) / 1000, reach = Math.max(this.w, this.h);
    ctx.clearRect(0, 0, this.w, this.h);
    for (let i = 0; i < this.n; i++) {
      const late = rnd(i, 7) * 0.4, p = smooth(Math.min(1, Math.max(0, (this.p - late * 0.9) / (1 - 0.36)))); // each bubble leaves a little later than the last
      locate(this.from, i, s, a); let dot = a;
      if (p > 0) {
        locate(this.to, i, s, b);
        if (p < 1) { // arc out sideways on the way, so the pictures pour into each other
          const swing = Math.sin(p * Math.PI) * (18 + 70 * rnd(i, 9)) * (rnd(i, 4) > 0.5 ? 1 : -1), dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
          a.x = mix(a.x, b.x, p) - dy / d * swing; a.y = mix(a.y, b.y, p) + dx / d * swing; a.r = mix(a.r, b.r, p); a.fill = mix(a.fill, b.fill, p); a.a = mix(a.a, b.a, p);
        } else dot = b;
      }
      let { x, y } = dot; let alpha = dot.a, r = dot.r;
      if (age < 2.2) { const e = Math.min(1, Math.max(0, (age - rnd(i, 5) * 0.7) / 1.4)), k = (1 - e) ** 4, ang = rnd(i, 6) * Math.PI * 2; x += Math.cos(ang) * reach * 0.6 * k; y += Math.sin(ang) * reach * 0.6 * k; alpha *= 1 - k; }
      x += cx; y += cy;
      const on = this.lit === null || (i < MAIN && this.lit.has(i)); this.dim[i] = mix(this.dim[i]!, on ? 1 : 0, ease);
      let g = this.glow[i]!;
      if (this.options.shade) { const near = this.pointer.active ? Math.max(0, 1 - Math.hypot(x - this.pointer.x, y - this.pointer.y) / 92) : 0; g = near > g ? mix(g, near, Math.min(1, ease * 2)) : g * (1 - ease * 0.055); this.glow[i] = g; } // pencil marks fade slowly
      const fill = Math.min(1, dot.fill * this.dim[i]! + g * 1.3); alpha *= 0.4 + 0.6 * this.dim[i]!; r *= 1 + g * 0.22;
      if (alpha < 0.02 || r < 0.3 || x < -40 || y < -40 || x > this.w + 40 || y > this.h + 40) continue;
      const from = this.colors[a.tone], to = p > 0 ? this.colors[b.tone] : from, m = dot === b ? 1 : p, c = `rgb(${mix(from[0], to[0], m) | 0},${mix(from[1], to[1], m) | 0},${mix(from[2], to[2], m) | 0})`;
      ctx.globalAlpha = alpha;
      if (r > 2.6) { ctx.strokeStyle = c; ctx.lineWidth = Math.max(1.1, r * 0.17); ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.stroke(); }
      if (fill > 0.02) { ctx.fillStyle = c; ctx.globalAlpha = alpha * Math.min(1, fill * 1.4); ctx.beginPath(); ctx.arc(x, y, r * (0.5 + 0.5 * fill), 0, 6.2832); ctx.fill(); }
    }
    ctx.globalAlpha = 1;
  }
}
