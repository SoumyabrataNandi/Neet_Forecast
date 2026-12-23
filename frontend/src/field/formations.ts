/** Where each bubble sits in each picture. Pure functions: the same input always gives the same place, so any two pictures can be blended. */
import type { Subject } from "../lib/types";

export const MAIN = 180;
/** x and y in CSS pixels from the middle of the drawing area, z from -1 (far) to 1 (near) */
export interface Dot { x: number; y: number; z: number; r: number; /** 0 outline, 1 shaded in */ fill: number; a: number; tone: Tone }
export type Tone = "ink" | "Physics" | "Chemistry" | "Biology" | "accent" | "soft";
export interface Scene {
  w: number; h: number; n: number; t: number;
  /** turning of the helix set by the pointer */ turn: number;
  /** subject of each of the 180 questions */ subjects: Subject[];
  /** share of the 180 that is shaded in, for the accuracy picture */ share: number;
  /** 0 to 1: how far the giant bubble is shaded in, and in which colour */ answered: number; right: boolean;
}
export type Formation = "helix" | "sheet" | "giant" | "page" | "orbits" | "half" | "pulse" | "ribbon";

const TAU = Math.PI * 2;
/** repeatable noise from 0 to 1 */
export const rnd = (i: number, k = 0): number => { const s = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return s - Math.floor(s); };

function helix(i: number, s: Scene, o: Dot, flat: boolean): void {
  const len = flat ? s.w * 1.16 : s.h * 1.3, R = flat ? s.h * 0.3 : Math.min(s.w * 0.36, s.h * 0.27), turns = flat ? s.w / 420 : 1.75;
  const strand = i % 5, step = Math.floor(i / 5), steps = Math.ceil(s.n / 5), u = (step + (strand > 1 ? 0 : strand * 0.5)) / steps;
  const ang = u * turns * TAU + s.t * 0.32 + s.turn, middle = (u - 0.5) * len;
  let across: number, z: number, along = middle;
  if (strand < 2) { const p = ang + strand * Math.PI; across = Math.cos(p) * R; z = Math.sin(p); o.r = 1; o.tone = strand ? "accent" : "ink"; }
  else { // rungs: the bubbles of every eight steps join up into one line between the strands
    const spot = (step % 8) * 3 + strand - 2, v = (step - step % 8) / steps, k = (spot / 23 - 0.5) * 1.78, p = v * turns * TAU + s.t * 0.32 + s.turn;
    across = Math.cos(p) * R * k; z = Math.sin(p) * k; along = (v - 0.5) * len; o.r = 0.5; o.a = 0.85; o.tone = "soft";
  }
  const base = Math.max(5, Math.min(flat ? s.h * 0.055 : s.w * 0.03, 15));
  o.r *= base * (0.74 + 0.34 * z); o.z = z; o.a *= 0.42 + 0.58 * (z + 1) / 2;
  if (flat) { o.x = along; o.y = across; } else { const tilt = 0.3; o.x = across * Math.cos(tilt) - along * Math.sin(tilt); o.y = across * Math.sin(tilt) + along * Math.cos(tilt); }
}

/** The answer sheet: three blocks, fifteen across. */
function grid(i: number, s: Scene, o: Dot): boolean {
  if (i >= MAIN) { const m = i % MAIN; grid(m, s, o); o.a = 0; o.r *= 0.5; return false; }
  const cols = 15, gapRows = 1.1, rows = 12 + gapRows * 2, cell = Math.min(s.w / (cols + 0.6), s.h / (rows + 0.4), 46);
  const block = i < 45 ? 0 : i < 90 ? 1 : 2, row = Math.floor(i / cols);
  o.x = ((i % cols) - (cols - 1) / 2) * cell; o.y = (row + block * gapRows - (rows - 1) / 2) * cell; o.r = cell * 0.36; o.tone = s.subjects[i] ?? "ink"; o.fill = 1;
  return true;
}

const place: Record<Formation, (i: number, s: Scene, o: Dot) => void> = {
  helix: (i, s, o) => helix(i, s, o, false),
  ribbon: (i, s, o) => helix(i, s, o, true),
  sheet: grid,
  half: (i, s, o) => {
    if (!grid(i, s, o)) return;
    const shaded = i < Math.round(MAIN * s.share); o.fill = shaded ? 1 : 0; o.tone = shaded ? "accent" : "ink"; o.a = shaded ? 1 : 0.5;
  },
  giant: (i, s, o) => { // one huge answer bubble: a ring, and an inside that is shaded in when an option is picked
    const R = Math.min(s.w, s.h) * 0.4, ring = Math.min(260, Math.round(s.n * 0.42));
    if (i < ring) { const p = i / ring * TAU + s.t * 0.06, d = (i % 2 ? 1 : -1) * R * 0.028; o.x = Math.cos(p) * (R + d); o.y = Math.sin(p) * (R + d); o.r = Math.max(3.4, R * 0.026); o.fill = 1; o.tone = "ink"; return; }
    const k = i - ring, m = s.n - ring, q = Math.sqrt((k + 0.5) / m), p = k * 2.39996, reach = Math.min(1, Math.max(0, s.answered * 1.5 - q * 0.5));
    o.x = Math.cos(p) * q * R * 0.88; o.y = Math.sin(p) * q * R * 0.88; o.r = R * 0.052 * (0.35 + 0.65 * reach) * (560 / Math.max(m, 200)) ** 0.5; o.fill = 1; o.a = 0.1 + 0.9 * reach; o.tone = reach > 0.02 ? (s.right ? "Biology" : "accent") : "ink";
  },
  page: (i, s, o) => { // lines of text; two of them are the lines a question came from
    const W = Math.min(s.w * 0.8, s.h * 0.66, 460), H = W * 1.36, lines = 17, per = Math.ceil(s.n / lines), line = Math.floor(i / per), k = i % per;
    const short = [0.55, 1, 0.97, 1, 0.62, 0, 1, 0.96, 1, 0.98, 0.7, 0, 1, 0.95, 1, 0.98, 0.45][line] ?? 0, u = k / per;
    o.x = (u - 0.5) * W * 0.8; o.y = ((line + 0.5) / lines - 0.5) * H * 0.84; o.fill = 1; o.r = Math.max(1.5, W * 0.0068) * (line === 0 ? 1.5 : 1);
    o.a = u <= short && rnd(k, line) > 0.13 ? 1 : 0; o.tone = "ink"; if (line === 8 || line === 9) { o.r *= 1.7; o.tone = "accent"; }
  },
  orbits: (i, s, o) => { // 1, 3, 7 and 21 bubbles: the days until a topic comes back
    const R = Math.min(s.w, s.h) * 0.46, rings = [[1, 0], [3, 0.38], [7, 0.68], [21, 1]] as const; let k = i;
    for (const [count, at] of rings) {
      if (k < count) { const p = k / count * TAU - Math.PI / 2 + s.t * (0.34 - at * 0.26); o.x = Math.cos(p) * R * at; o.y = Math.sin(p) * R * at; o.r = R * (at ? 0.062 : 0.115); o.fill = 1; o.tone = at === 0 ? "accent" : "ink"; return; }
      k -= count;
    }
    const ring = rings[1 + i % 3]![1], p = rnd(i) * TAU + s.t * (0.34 - ring * 0.26); o.x = Math.cos(p) * R * ring; o.y = Math.sin(p) * R * ring; o.r = 1.3; o.fill = 1; o.a = 0.42; o.tone = "ink";
  },
  pulse: (i, s, o) => { // the line in the logo
    const pts = [[-1, 0.28], [-0.62, 0.28], [-0.36, -0.22], [-0.04, 0.62], [0.34, -0.36], [0.86, -0.82]] as const, u = i / s.n * (pts.length - 1), a = Math.min(pts.length - 2, Math.floor(u)), f = u - a;
    const wide = Math.min(s.w * 0.42, 560), high = Math.min(s.h * 0.34, 230), lane = (i % 4 - 1.5) * 9, wave = Math.sin(s.t * 1.6 - u * 1.5) * 3;
    o.x = (pts[a]![0] + (pts[a + 1]![0] - pts[a]![0]) * f) * wide; o.y = (pts[a]![1] + (pts[a + 1]![1] - pts[a]![1]) * f) * high + lane + wave; o.r = 3.4 + 2.2 * rnd(i, 2); o.fill = rnd(i, 3) > 0.4 ? 1 : 0; o.tone = i % 3 ? "ink" : "accent"; o.a = 0.92;
  },
};

export function locate(f: Formation, i: number, s: Scene, o: Dot): Dot {
  o.x = 0; o.y = 0; o.z = 0; o.r = 4; o.fill = 0; o.a = 1; o.tone = "ink"; place[f](i, s, o); return o;
}
