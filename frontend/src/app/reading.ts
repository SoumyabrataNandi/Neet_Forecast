/** Reading mode for textbook chapters and revision notes: everything but the pages steps aside, and the browser reads them aloud. */
import { $, all, hit, maybe, readJson, writeJson } from "../lib/dom";
import { swap } from "../lib/motion";
import { borrowLook } from "../lib/prefs";
import { meta, st, toast, view } from "./core";
import { listen, player, playerKey, unlock } from "./speak";

const TONES = { white: "White", warm: "Warm", night: "Night" } as const;
type Tone = keyof typeof TONES;
const saved = readJson<{ on?: unknown; tone?: unknown; marks?: unknown }>("neet:reading", {});
const now = { on: saved.on === true, tone: (typeof saved.tone === "string" && Object.hasOwn(TONES, saved.tone) ? saved.tone : "warm") as Tone, marks: saved.marks !== false };
const root = document.documentElement;

/** What can be read here: a chapter's pages, the notes, or nothing. */
const place = (): "book" | "notes" | null => (st.tab === "revise" ? "notes" : st.tab === "ncert" && st.ch && meta.viewer ? "book" : null);
const active = (): boolean => now.on && place() !== null;
const pieces = (): HTMLElement[] => all(place() === "book" ? ".pages figure" : ".note-card, .nch", view);

const knob = '<i class="knob" aria-hidden="true"></i>';
/** The switch that sections put on their page. */
export const readSwitch = (): string => `<button type="button" class="btn small switch read-switch" role="switch" aria-checked="${now.on}" data-read data-tip="Shows only the pages and reads them aloud. Press R to switch it on or off.">Reading mode ${knob}</button>`;

const bar = document.createElement("div");
bar.className = "read-bar"; bar.hidden = true; bar.setAttribute("role", "region"); bar.setAttribute("aria-label", "Reading mode");
bar.innerHTML = `<button type="button" class="btn small" id="read-exit" data-read><svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8"/></svg><span>Exit<span class="long"> reading mode</span></span></button>
  <p class="read-where"><strong></strong><span></span></p>
  <div class="read-tools"><div class="tp-seg" role="group" aria-label="Paper">${(Object.keys(TONES) as Tone[]).map(t => `<button type="button" data-tone="${t}"><i class="tone ${t}" aria-hidden="true"></i>${TONES[t]}</button>`).join("")}</div>
  <button type="button" class="btn small switch" role="switch" data-marks>Highlights ${knob}</button></div>`;
$("#top").after(bar);

function where(): void {
  if (bar.hidden) return;
  const p = pieces(), line = innerHeight * 0.4; let i = 0; p.forEach((x, k) => { if (x.getBoundingClientRect().top < line) i = k; });
  const end = root.scrollHeight - innerHeight; bar.style.setProperty("--w", String(end > 0 ? Math.min(1, scrollY / end) : 1));
  const label = place() === "book" ? `${maybe("figcaption", p[i])?.textContent ?? ""}, ${i + 1} of ${p.length}` : "";
  const out = $(".read-where span", bar); if (out.textContent !== label) out.textContent = label;
}
let waiting = false;
const later = (): void => { if (!waiting && !bar.hidden) { waiting = true; requestAnimationFrame(() => { waiting = false; where(); }); } };
addEventListener("scroll", later, { passive: true }); addEventListener("resize", later);

/** Brings the page in line with the settings. Called after every section is drawn. */
export function showReading(): void {
  const on = active();
  if (on) { root.dataset.reading = place()!; root.dataset.readMarks = now.marks ? "on" : "off"; } else { delete root.dataset.reading; delete root.dataset.readMarks; }
  borrowLook(on ? (now.tone === "white" ? { mode: "light" } : { theme: "paper", mode: now.tone === "warm" ? "light" : "dark" }) : null);
  root.toggleAttribute("data-night", on && now.tone === "night");
  bar.hidden = !on; player(on && !(place() === "book" && meta.viewer !== "image")); all(".read-switch", view).forEach(b => b.setAttribute("aria-checked", String(now.on)));
  if (!on) return;
  $(".read-where strong", bar).textContent = place() === "book" ? maybe(".reader h2", view)?.textContent ?? "" : "Revision notes";
  all("[data-tone]", bar).forEach(b => b.setAttribute("aria-pressed", String(b.dataset.tone === now.tone)));
  const m = $("[data-marks]", bar); m.hidden = place() !== "book"; m.setAttribute("aria-checked", String(now.marks));
  where();
}
const save = (): void => writeJson("neet:reading", now);

/** Switches the mode and keeps the page being read where it is on the screen. */
function toggle(): void {
  if (!place()) return;
  const el = pieces().find(p => p.getBoundingClientRect().bottom > 120), top = Math.min(el?.getBoundingClientRect().top ?? 0, innerWidth > 760 ? 86 : 126); // clear of the bar
  now.on = !now.on; save(); if (now.on) unlock();
  void swap(() => { showReading(); if (el) scrollBy({ top: el.getBoundingClientRect().top - top, behavior: "instant" }); where(); }, "set")
    .then(() => { (now.on ? maybe("#listen") ?? maybe("#read-exit") : maybe(".read-switch", view))?.focus({ preventScroll: true }); if (now.on && !maybe(".player")?.hidden) void listen(); });
  toast(now.on ? "Reading aloud. Press any line to jump to it" : "Reading mode off");
}
document.addEventListener("click", e => { if (hit(e, "[data-read]")) toggle(); });
bar.addEventListener("click", e => {
  const tone = hit(e, "[data-tone]")?.dataset.tone;
  if (tone) now.tone = tone as Tone; else if (hit(e, "[data-marks]")) now.marks = !now.marks; else return;
  save(); showReading();
});
document.addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open], #theme-panel:not([hidden])")) return;
  if (e.target instanceof HTMLElement && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName))) return;
  if (active() && playerKey(e)) { e.preventDefault(); return; }
  if (e.key.toLowerCase() === "r" || (e.key === "Escape" && active())) { e.preventDefault(); toggle(); }
});
