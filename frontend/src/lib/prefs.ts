import { all, hit, maybe, readJson, writeJson } from "./dom";

export const THEMES = { berry: "Berry", ocean: "Ocean", botany: "Botany", amber: "Amber", paper: "Paper" } as const;
export const MODES = { system: "System", light: "Light", dark: "Dark" } as const;
export const SCALES = { sm: "Compact", md: "Default", lg: "Large" } as const;
export interface Prefs { theme: keyof typeof THEMES; mode: keyof typeof MODES; scale: keyof typeof SCALES }

const DEFAULTS: Prefs = { theme: "berry", mode: "system", scale: "md" };
const has = <T extends object>(o: T, k: unknown): k is keyof T => typeof k === "string" && Object.hasOwn(o, k);
const dark = matchMedia("(prefers-color-scheme:dark)");
const saved = readJson<Partial<Prefs>>("neet:prefs", {});
export const prefs: Prefs = {
  theme: has(THEMES, saved.theme) ? saved.theme : DEFAULTS.theme,
  mode: has(MODES, saved.mode) ? saved.mode : DEFAULTS.mode,
  scale: has(SCALES, saved.scale) ? saved.scale : DEFAULTS.scale,
};
const isDefault = (): boolean => prefs.theme === DEFAULTS.theme && prefs.mode === DEFAULTS.mode && prefs.scale === DEFAULTS.scale;

/** A look that reading mode borrows while it is on. The person's own choice is not changed. */
let borrowed: { theme?: Prefs["theme"]; mode: "light" | "dark" } | null = null;
export function borrowLook(look: typeof borrowed): void { if (JSON.stringify(look) !== JSON.stringify(borrowed)) { borrowed = look; paint(); } }

function paint(): void {
  const resolved = isDark() ? "dark" : "light", d = document.documentElement.dataset;
  d.theme = borrowed?.theme ?? prefs.theme; d.modePref = prefs.mode; d.mode = resolved; d.scale = prefs.scale;
  for (const [attr, value] of [["mode", prefs.mode], ["theme", prefs.theme], ["scale", prefs.scale]] as const)
    all(`[data-set-${attr}]`).forEach(b => b.setAttribute("aria-pressed", String(b.getAttribute(`data-set-${attr}`) === value)));
  const lbl = maybe(".theme-label"), btn = maybe("#theme-btn");
  if (lbl) lbl.textContent = THEMES[prefs.theme];
  if (btn) btn.setAttribute("aria-label", `Theme: ${THEMES[prefs.theme]}, ${resolved} mode. Open display settings`);
  const reset = maybe<HTMLButtonElement>("#theme-reset");
  if (reset) reset.hidden = isDefault();
  const bar = maybe<HTMLMetaElement>("#meta-theme-color");
  if (bar) bar.content = getComputedStyle(document.documentElement).getPropertyValue("--omr").trim();
  document.dispatchEvent(new Event("themechange"));
}
export const isDark = (): boolean => (borrowed ? borrowed.mode === "dark" : prefs.mode === "system" ? dark.matches : prefs.mode === "dark");

function withWipe(apply: () => void, from?: Element | null): void {
  const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
  if (!from || calm || !document.startViewTransition) { apply(); return; }
  const r = from.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const root = document.documentElement; root.classList.add("wiping");
  const t = document.startViewTransition(apply);
  t.ready.then(() => root.animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))}px at ${x}px ${y}px)`] },
    { duration: 520, easing: "cubic-bezier(.77,0,.175,1)", pseudoElement: "::view-transition-new(root)" })).catch(() => { /* skipped by the browser */ });
  void t.finished.finally(() => root.classList.remove("wiping"));
}

/** Changes one setting with a circular wipe from the control that was used, where the browser supports it. */
export function setPref(key: keyof Prefs, value: string, from?: Element | null): string | null {
  const names = { theme: THEMES, mode: MODES, scale: SCALES }[key] as Record<string, string>;
  if (!has(names, value)) return null;
  const apply = (): void => { (prefs as unknown as Record<string, string>)[key] = value; writeJson("neet:prefs", prefs); paint(); };
  if (key === "scale") apply(); else withWipe(apply, from);
  return names[value] ?? null;
}
/** Restores Berry theme, System mode and Default text size. */
export function resetPrefs(from?: Element | null): void {
  withWipe(() => { Object.assign(prefs, DEFAULTS); writeJson("neet:prefs", prefs); paint(); }, from);
}

/** Wires the shared theme button and popover on any page. */
export function wireThemePanel(onSay?: (msg: string) => void): (open: boolean, back?: boolean) => void {
  const btn = maybe<HTMLButtonElement>("#theme-btn"), panel = maybe("#theme-panel");
  if (!btn || !panel) return () => { /* page has no theme control */ };
  const openTheme = (open: boolean, back = false): void => {
    panel.hidden = !open; btn.setAttribute("aria-expanded", String(open));
    if (open) (panel.querySelector<HTMLElement>('[data-set-theme][aria-pressed="true"]') ?? panel).focus({ preventScroll: true });
    else if (back) btn.focus({ preventScroll: true });
  };
  btn.addEventListener("click", () => openTheme(Boolean(panel.hidden)));
  panel.addEventListener("click", e => {
    const b = hit(e, "button"); if (!b) return;
    if (b.id === "theme-reset") { resetPrefs(b); onSay?.("Display settings reset"); return; }
    const { setMode, setTheme, setScale } = b.dataset;
    const said = setMode ? ["Appearance", setPref("mode", setMode, b)] : setTheme ? ["Theme", setPref("theme", setTheme, b)] : setScale ? ["Text size", setPref("scale", setScale)] : null;
    if (said?.[1]) onSay?.(said.join(": "));
  });
  document.addEventListener("click", e => { if (!panel.hidden && e.target instanceof Node && !panel.contains(e.target) && !btn.contains(e.target)) openTheme(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !panel.hidden) openTheme(false, true); });
  paint();
  return openTheme;
}

paint();
dark.addEventListener("change", () => { if (prefs.mode === "system") paint(); });
// The browser may skip the fade between two pages, for example after a redirect. That is not an error.
const skipped = (e: PageRevealEvent | PageSwapEvent): void => { e.viewTransition?.ready.catch(() => { /* no fade this time */ }); e.viewTransition?.finished.catch(() => { /* no fade this time */ }); };
addEventListener("pagereveal", skipped); addEventListener("pageswap", skipped);
