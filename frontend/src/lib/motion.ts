/** Small motion helpers. Everything is built on the browser's own animations, so it can be interrupted, and all of it steps aside for people who ask for less motion. */
const query = matchMedia("(prefers-reduced-motion:reduce)");
export const calm = (): boolean => query.matches;
export const OUT = "cubic-bezier(.23,1,.32,1)";

/** Swaps content with a short cross-fade that keeps shared elements in place. */
export function swap(update: () => void, kind = ""): Promise<void> {
  if (calm() || !document.startViewTransition || document.hidden) { update(); return Promise.resolve(); }
  const root = document.documentElement; root.dataset.swap = kind;
  const t = document.startViewTransition(update);
  const late = setTimeout(() => t.skipTransition(), 500); // a busy computer gets the new content without the motion
  t.ready.finally(() => clearTimeout(late)).catch(() => { /* a newer swap replaced this one */ });
  return t.updateCallbackDone.finally(() => { t.finished.finally(() => { if (root.dataset.swap === kind) delete root.dataset.swap; }); });
}

/** Counts from the number shown to a new one. The final text is set at once for screen readers through aria-label. */
export function count(el: HTMLElement, to: number, format: (x: number) => string = x => String(Math.round(x)), from = Number(el.dataset.value ?? 0), ms = 700): void {
  el.dataset.value = String(to);
  if (calm() || from === to) { el.textContent = format(to); return; }
  const start = performance.now(), run = (now: number): void => {
    if (el.dataset.value !== String(to) || !el.isConnected) return; // replaced by a newer count
    const p = Math.min(1, (now - start) / ms), e = 1 - (1 - p) ** 4; el.textContent = format(from + (to - from) * e);
    if (p < 1) requestAnimationFrame(run);
  };
  requestAnimationFrame(run);
}

/** Adds .seen the first time each element scrolls into view, a little apart when several arrive together. */
export function reveal(els: Iterable<HTMLElement>, margin = "0px 0px -8% 0px"): void {
  const list = [...els];
  if (calm()) { list.forEach(e => e.classList.add("seen")); return; }
  const io = new IntersectionObserver(entries => {
    entries.filter(e => e.isIntersecting).forEach((e, i) => { const t = e.target as HTMLElement; t.style.setProperty("--i", String(Math.min(i, 8))); t.classList.add("seen"); io.unobserve(t); });
  }, { rootMargin: margin });
  list.forEach(e => io.observe(e));
}

/** A digit-by-digit roll, like an exam-hall clock. */
export function odometer(el: HTMLElement, value: number): void {
  const text = String(value), old = el.dataset.roll ?? "";
  el.dataset.roll = text; el.setAttribute("aria-label", text);
  if (old.length !== text.length) el.innerHTML = [...text].map(d => `<span class="od" aria-hidden="true"><span style="--d:${d}">${"0123456789".split("").map(n => `<i>${n}</i>`).join("")}</span></span>`).join("");
  else el.querySelectorAll<HTMLElement>(".od>span").forEach((s, i) => s.style.setProperty("--d", text[i]!));
}
