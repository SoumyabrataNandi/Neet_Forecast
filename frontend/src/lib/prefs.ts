import { all, maybe, readJson, writeJson } from "./dom";

export const THEMES = { berry: "Berry", ocean: "Ocean", botany: "Botany", amber: "Amber", paper: "Paper" } as const;
export const MODES = { system: "System", light: "Light", dark: "Dark" } as const;
export const SCALES = { sm: "Compact", md: "Default", lg: "Large" } as const;
export interface Prefs { theme: keyof typeof THEMES; mode: keyof typeof MODES; scale: keyof typeof SCALES }

const has = <T extends object>(o: T, k: unknown): k is keyof T => typeof k === "string" && Object.hasOwn(o, k);
const dark = matchMedia("(prefers-color-scheme:dark)");
const saved = readJson<Partial<Prefs>>("neet:prefs", {});
export const prefs: Prefs = {
  theme: has(THEMES, saved.theme) ? saved.theme : "berry",
  mode: has(MODES, saved.mode) ? saved.mode : "system",
  scale: has(SCALES, saved.scale) ? saved.scale : "md",
};

function paint(): void {
  const d = document.documentElement.dataset;
  d.theme = prefs.theme; d.modePref = prefs.mode; d.mode = isDark() ? "dark" : "light"; d.scale = prefs.scale;
  for (const [attr, value] of [["mode", prefs.mode], ["theme", prefs.theme], ["scale", prefs.scale]] as const)
    all(`[data-set-${attr}]`).forEach(b => b.setAttribute("aria-pressed", String(b.getAttribute(`data-set-${attr}`) === value)));
  const bar = maybe<HTMLMetaElement>("#meta-theme-color");
  if (bar) bar.content = getComputedStyle(document.documentElement).getPropertyValue("--omr").trim();
  document.dispatchEvent(new Event("themechange"));
}
export const isDark = (): boolean => (prefs.mode === "system" ? dark.matches : prefs.mode === "dark");

/** Changes one setting with a circular wipe from the control that was used, where the browser supports it. */
export function setPref(key: keyof Prefs, value: string, from?: Element | null): string | null {
  const names = { theme: THEMES, mode: MODES, scale: SCALES }[key] as Record<string, string>;
  if (!has(names, value)) return null;
  const apply = (): void => { (prefs as unknown as Record<string, string>)[key] = value; writeJson("neet:prefs", prefs); paint(); };
  const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
  if (!from || calm || key === "scale" || !document.startViewTransition) apply();
  else {
    const r = from.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const root = document.documentElement; root.classList.add("wiping");
    const t = document.startViewTransition(apply);
    t.ready.then(() => root.animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))}px at ${x}px ${y}px)`] },
      { duration: 520, easing: "cubic-bezier(.77,0,.175,1)", pseudoElement: "::view-transition-new(root)" })).catch(() => { /* skipped by the browser */ });
    void t.finished.finally(() => root.classList.remove("wiping"));
  }
  return names[value] ?? null;
}
paint();
dark.addEventListener("change", () => { if (prefs.mode === "system") paint(); });
// The browser may skip the fade between two pages, for example after a redirect. That is not an error.
const skipped = (e: PageRevealEvent | PageSwapEvent): void => { e.viewTransition?.ready.catch(() => { /* no fade this time */ }); e.viewTransition?.finished.catch(() => { /* no fade this time */ }); };
addEventListener("pagereveal", skipped); addEventListener("pageswap", skipped);
