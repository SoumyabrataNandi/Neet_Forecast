// Built as a small classic script and run before the page is drawn, so the saved theme never flashes.
(() => {
  // Links from before the tool moved from / to /app
  if (location.pathname === "/" && /^#(paper|weightage|ncert|revise|accuracy)\b/.test(location.hash)) location.replace("/app" + location.hash);
  let p: Record<string, unknown> = {};
  try { p = JSON.parse(localStorage.getItem("neet:prefs") ?? "{}") as Record<string, unknown>; } catch { /* damaged or blocked */ }
  const pick = (value: unknown, allowed: string[]): string => (typeof value === "string" && allowed.includes(value) ? value : allowed[0]!);
  const mode = pick(p.mode, ["system", "light", "dark"]), d = document.documentElement;
  d.dataset.theme = pick(p.theme, ["berry", "ocean", "botany", "amber", "paper"]);
  d.dataset.modePref = mode;
  d.dataset.mode = mode === "system" ? (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light") : mode;
  d.dataset.scale = pick(p.scale, ["md", "sm", "lg"]);
  d.classList.add("js");
})();
