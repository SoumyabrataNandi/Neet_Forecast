/** Finds an element that the page is known to contain; a missing one is a bug, so it fails loudly. */
export function $<T extends Element = HTMLElement>(selector: string, root: ParentNode = document): T {
  const el = root.querySelector<T>(selector);
  if (!el) throw new Error(`Missing element: ${selector}`);
  return el;
}
export const maybe = <T extends Element = HTMLElement>(selector: string, root: ParentNode = document): T | null => root.querySelector<T>(selector);
export const all = <T extends Element = HTMLElement>(selector: string, root: ParentNode = document): T[] => [...root.querySelectorAll<T>(selector)];

/** The nearest matching ancestor of an event's target. */
export const hit = <T extends Element = HTMLElement>(e: Event, selector: string): T | null => (e.target instanceof Element ? e.target.closest<T>(selector) : null);

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const esc = (s: unknown): string => String(s).replace(/[&<>"']/g, c => ENTITIES[c] ?? c);
export const pct = (x: number): string => `${Math.round(x * 100)}%`;
export const one = (x: number): string => x.toFixed(1);
export const plural = (n: number, word: string): string => `${n} ${word}${n === 1 ? "" : "s"}`;

/** Saved JSON, or the fallback when it is missing, damaged or storage is blocked. */
export function readJson<T>(key: string, fallback: T): T {
  try { return (JSON.parse(localStorage.getItem(key) ?? "null") as T | null) ?? fallback; } catch { return fallback; }
}
export function writeJson(key: string, value: unknown): void {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage full or blocked: carry on without saving */ }
}
