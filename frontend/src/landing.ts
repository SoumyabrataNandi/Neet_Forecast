/** The landing page: one set of 180 bubbles that becomes a new picture as each part scrolls in. */
import "./site";
import { $, all, esc, hit, maybe } from "./lib/dom";
import { Field } from "./field/field";
import type { Formation } from "./field/formations";
import type { Preview, Subject } from "./lib/types";

const stage = $("#stage"), canvas = $<HTMLCanvasElement>("#sky"), wide = matchMedia("(min-width:961px)");
const scenes = all(".scene", stage).map(el => ({ el, of: el.dataset.of ?? "", picture: el.dataset.picture as Formation }));
/** On a phone the bubbles live in a shallow strip above the text, where a lying helix fits better. */
const picture = (i: number): Formation => { const p = scenes[Math.min(i, scenes.length - 1)]!.picture; return p === "helix" && !wide.matches ? "ribbon" : p; };
const field = new Field(canvas, picture(0), { shade: true, enter: true, frame: (w, h) => (wide.matches ? { x: w * 0.52, y: 72, w: w * 0.45, h: h - 88 } : { x: w * 0.06, y: 0, w: w * 0.88, h }) });

/* ---------- scrolling ---------- */
function follow(): void {
  const vh = innerHeight, line = wide.matches ? 0 : canvas.clientHeight; let at = 0, p = 0;
  for (let i = 1; i < scenes.length; i++) { // the next part rises from the bottom of the window to its resting place
    const top = scenes[i]!.el.getBoundingClientRect().top; if (top >= vh) break;
    at = i - 1; p = Math.min(1, (vh - top) / (vh - line));
  }
  field.blend(picture(at), picture(at + 1), p);
  const now = scenes[Math.min(p > 0.5 ? at + 1 : at, scenes.length - 1)]!.of;
  if (stage.dataset.scene !== now) { stage.dataset.scene = now; field.recolor(); }
  if (stage.getBoundingClientRect().bottom > 72) document.body.dataset.scene = now; else delete document.body.dataset.scene; // the header takes the colour under it
}
let queued = false;
const queue = (): void => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; follow(); }); } };
addEventListener("scroll", queue, { passive: true }); addEventListener("resize", queue); wide.addEventListener("change", queue); follow();

/* ---------- chapters ---------- */
const list = $("#slot-list");
fetch("/api/preview").then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json() as Promise<Preview>; }).then(({ chapters }) => {
  const order: Subject[] = ["Physics", "Chemistry", "Biology"], slots = new Map<string, Set<number>>(), subjects: Subject[] = [];
  for (const s of order) for (const c of chapters.filter(x => x.subject === s)) { slots.set(c.id, new Set(Array.from({ length: c.slots }, (_, k) => subjects.length + k))); for (let k = 0; k < c.slots; k++) subjects.push(s); }
  field.subjects = subjects;
  list.innerHTML = chapters.slice(0, 6).map(c => `<button type="button" data-c="${esc(c.id)}" aria-pressed="false" style="--c:var(--${c.subject.toLowerCase()})"><span>${esc(c.name)}</span><strong>${c.expected.toFixed(1)}</strong></button>`).join("");
  let held: string | null = null;
  const show = (id: string | null): void => field.highlight(id === null ? null : slots.get(id) ?? null);
  list.addEventListener("click", e => {
    const id = hit(e, "button")?.dataset.c; if (!id) return; held = held === id ? null : id; show(held);
    all("button", list).forEach(b => b.setAttribute("aria-pressed", String(b.dataset.c === held)));
  });
  if (matchMedia("(hover:hover)").matches) { list.addEventListener("pointerover", e => { const id = hit(e, "button")?.dataset.c; if (id) show(id); }); list.addEventListener("pointerleave", () => show(held)); }
  // a chosen chapter is only about the answer sheet, so it lets go when that part leaves
  new IntersectionObserver(([e]) => { if (!e?.isIntersecting && held) { held = null; show(null); all("button", list).forEach(b => b.setAttribute("aria-pressed", "false")); } }).observe(list);
}).catch(() => { list.hidden = true; });

/* ---------- one question ---------- */
const form = $<HTMLFormElement>("#try");
form.addEventListener("submit", e => e.preventDefault());
form.addEventListener("change", e => {
  if (!(e.target instanceof HTMLInputElement)) return;
  const pick = Number(e.target.value), ok = pick === 1;
  all(".opt", form).forEach((o, i) => { o.classList.toggle("right", i === 1); o.classList.toggle("wrong", i === pick && !ok); });
  field.answer(ok);
  $("#try-out").innerHTML = `<b class="mark ${ok ? "good" : "bad"}">${ok ? "+4" : "−1"}</b><p><strong>${ok ? "Correct." : "The answer is red algae."}</strong> Read it in NCERT Biology, Class 11, page 26, section 3.1 Algae.${ok ? "" : " In your account, this topic would now be on your revision list."}</p>`;
});

/* ---------- accuracy ---------- */
const cells = all<HTMLButtonElement>("[data-share]");
const shade = (b: HTMLButtonElement): void => { field.share = Number(b.dataset.share); cells.forEach(c => c.setAttribute("aria-pressed", String(c === b))); };
cells.forEach(b => b.addEventListener("click", () => shade(b)));
const first = cells.find(b => b.textContent === "53%"); if (first) shade(first);

const end = maybe<HTMLCanvasElement>("#end");
if (end) new Field(end, "pulse", { count: 300, frame: (w, h) => (w > 900 ? { x: w * 0.42, y: 0, w: w * 0.58, h } : { x: 0, y: h * 0.45, w, h: h * 0.55 }) });
