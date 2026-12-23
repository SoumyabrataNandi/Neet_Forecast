/** Reads the chapter or the notes aloud with the browser's own voice, marking the sentence being read and turning the pages. */
import { $, all, esc, hit, maybe, readJson, writeJson } from "../lib/dom";
import { calm } from "../lib/motion";
import { parts, spoken, words } from "../lib/spoken";
import { st, toast, view } from "./core";

type Box = [number, number, number, number];
type Sentence = [text: string, boxes: Box[]];
/** One thing to say. `mark` shows it on the page and returns what to keep in sight. */
interface Line { say: () => string; top: () => number; mark: () => HTMLElement | null }

const synth: SpeechSynthesis | null = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window ? window.speechSynthesis : null;
const SPEEDS = [0.75, 1, 1.25, 1.5, 2] as const;
const saved = readJson<{ speed?: unknown; voice?: unknown }>("neet:voice", {});
const own = { speed: SPEEDS.find(s => s === saved.speed) ?? 1, voice: typeof saved.voice === "string" ? saved.voice : "" };

/* ---------- voices ---------- */
let failed = new Set<string>(); // voices that did not work in this visit
const english = (): SpeechSynthesisVoice[] => {
  const rank = (v: SpeechSynthesisVoice): number => { const l = v.lang.replace("_", "-").toLowerCase(); return (l === "en-in" ? 0 : l === "en-gb" ? 2 : l === "en-us" ? 4 : 6) + (/natural|google|enhanced|premium/i.test(v.name) ? 0 : 1); };
  return (synth?.getVoices() ?? []).filter(v => /^en\b/i.test(v.lang.replace("_", "-"))).sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name));
};
const voice = (): SpeechSynthesisVoice | undefined => { const vs = english().filter(v => !failed.has(v.voiceURI)); return vs.find(v => v.voiceURI === own.voice) ?? vs[0]; };
const PLACES: Record<string, string> = { in: "India", gb: "UK", us: "US", au: "Australia", ie: "Ireland", za: "South Africa", ca: "Canada", nz: "New Zealand" };
const label = (v: SpeechSynthesisVoice): string => {
  const area = v.lang.split(/[-_]/)[1]?.toLowerCase() ?? "", name = v.name.replace(/^(?:Microsoft|Google)\s+/, "").replace(/\s*(?:Online )?\(Natural\)|\s+-\s+English.*$/g, "").replace(/\s+-\s+English.*$/, "").trim();
  return `${name}${PLACES[area] && !name.includes(PLACES[area]!) ? `, ${PLACES[area]}` : ""}`;
};

/* ---------- the player ---------- */
const svg = (d: string): string => `<svg viewBox="0 0 20 20" aria-hidden="true">${d}</svg>`;
const dock = document.createElement("div");
dock.className = "player"; dock.hidden = true; dock.setAttribute("role", "region"); dock.setAttribute("aria-label", "Read aloud");
dock.innerHTML = synth ? `<button type="button" class="pl-step" data-step="-1" aria-label="Previous sentence" data-tip="Previous sentence (left arrow)">${svg('<path d="M15 4.5 7.5 10l7.5 5.5zM5 4.5v11"/>')}</button>
  <button type="button" class="pl-main" id="listen"><span class="pl-ico">${svg('<path class="p" d="M6.5 4.2v11.6L16 10z"/>')}<span class="pl-wave" aria-hidden="true"><i></i><i></i><i></i><i></i></span></span><span class="pl-say">Listen</span></button>
  <button type="button" class="pl-step" data-step="1" aria-label="Next sentence" data-tip="Next sentence (right arrow)">${svg('<path d="m5 4.5 7.5 5.5L5 15.5zM15 4.5v11"/>')}</button>
  <label class="pl-pick"><span>Speed</span><select id="pl-speed">${SPEEDS.map(s => `<option value="${s}">${s}×</option>`).join("")}</select></label>
  <label class="pl-pick pl-voice"><span>Voice</span><select id="pl-voice"></select></label>`
  : `<p class="pl-none">This browser cannot read aloud. Open the page in Chrome, Edge or Safari to listen.</p>`;
document.body.append(dock);

type State = "off" | "on" | "paused";
let state: State = "off", turn = 0, lines: Line[] = [], at = 0, part = 0, guard: number | undefined, handsOn = 0, woke = false; // woke: a voice has started in this visit
const kept = new Set<SpeechSynthesisUtterance>(); // Chrome drops the end event of an utterance nobody holds

function face(): void {
  if (!synth) return;
  dock.dataset.state = state; $(".pl-say", dock).textContent = state === "on" ? (woke ? "Pause" : "Starting…") : state === "paused" ? "Continue" : "Listen";
  all<HTMLButtonElement>(".pl-step", dock).forEach(b => { b.disabled = state === "off"; });
}
function voices(): void {
  if (!synth) return;
  const vs = english(), now = voice(), box = $<HTMLSelectElement>("#pl-voice", dock);
  box.innerHTML = vs.map(v => `<option value="${esc(v.voiceURI)}">${esc(label(v))}</option>`).join(""); if (now) box.value = now.voiceURI;
  $(".pl-voice", dock).hidden = vs.length < 2;
}
if (synth) {
  $<HTMLSelectElement>("#pl-speed", dock).value = String(own.speed); voices(); face(); synth.addEventListener?.("voiceschanged", voices);
}

/* ---------- what there is to read ---------- */
const texts = new Map<string, Promise<Sentence[][]>>();
const chapterText = (file: string): Promise<Sentence[][]> => {
  let p = texts.get(file);
  if (!p) { p = fetch(`/ncert/${file}/text.json`).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json() as Promise<Sentence[][]>; }); p.catch(() => texts.delete(file)); texts.set(file, p); }
  return p;
};
const clear = (): void => { all(".saying", view).forEach(x => x.remove()); all(".is-said", view).forEach(x => x.classList.remove("is-said")); };

async function gather(): Promise<Line[]> {
  if (st.tab === "ncert" && st.ch) {
    const pages = await chapterText(st.ch);
    return pages.flatMap((p, i) => { const sheet = (): HTMLElement | null => maybe(`#pg${i} .sheetpage`, view); return p.map(([text, boxes]): Line => ({
      say: () => words(text),
      top: () => { const r = sheet()?.getBoundingClientRect(); return r ? r.top + (boxes[0]?.[1] ?? 0) / 100 * r.height : 0; },
      mark: () => {
        const s = sheet(); if (!s) return null;
        s.insertAdjacentHTML("beforeend", boxes.map(([x, y, w, h]) => `<i class="saying" style="left:${x - 0.4}%;top:${y - 0.1}%;width:${w + 0.8}%;height:${h + 0.2}%"></i>`).join(""));
        return maybe(".saying", s);
      },
    })); });
  }
  // notes: topic names and their points; a closed chapter is opened when its turn comes
  return all(".nch>summary>span, .note-card h3, .note-card li", $("#notes")).filter(e => e.offsetParent).map((e): Line => ({ say: () => spoken(e), top: () => e.getBoundingClientRect().top, mark: () => { if (!e.isConnected) return null; e.classList.add("is-said"); return e; } }));
}
/** Opening a closed chapter of notes adds lines after the one being read. */
async function openChapter(): Promise<void> {
  const d = maybe<HTMLDetailsElement>(".nch:has(>summary>.is-said)", view); if (!d || d.open) return;
  d.open = true; await new Promise(r => setTimeout(r, 60)); // its cards are drawn when it opens
  const fresh = await gather(), said = maybe(".is-said", view), y = said?.getBoundingClientRect().top ?? 0;
  const i = fresh.findIndex(l => Math.abs(l.top() - y) < 2); if (i >= 0) { lines = fresh; at = i; }
}

/* ---------- speaking ---------- */
const roof = (): number => (maybe(".read-bar")?.getBoundingClientRect().bottom ?? 0) + 8;
function follow(el: HTMLElement): void {
  if (Date.now() - handsOn < 5000) return; // the student is scrolling: leave the page alone
  const r = el.getBoundingClientRect(), low = innerHeight - 170;
  if (r.top < roof() || r.bottom > low) scrollBy({ top: r.top - roof() - (low - roof()) * 0.22, behavior: calm() ? "instant" : "smooth" });
}
/** Cuts off what is being said, if anything is. */
const hush = (): boolean => { turn++; clearTimeout(guard); const cut = kept.size > 0; kept.clear(); if (cut) synth?.cancel(); return cut; };

function speak(): void {
  if (!synth) return; const was = hush(), mine = turn, l = lines[at];
  if (!l) { stop(); toast("That is the end"); return; }
  if (document.querySelector("dialog[open]")) { pause(); return; }
  clear(); const el = l.mark(); if (el) follow(el); else { stop(); if (st.tab === "revise") void listen(); return; } // the notes were drawn again: start from what is in view
  const v = voice(), bits = parts(l.say(), v && !v.localService ? 160 : 240), text = bits[part];
  const next = (): void => { if (mine !== turn) return; if (part + 1 < bits.length) { part++; speak(); } else if (st.tab === "revise") void openChapter().then(() => { if (mine === turn) { at++; part = 0; speak(); } }); else { at++; part = 0; speak(); } };
  if (!text) { next(); return; }
  const u = new SpeechSynthesisUtterance(text); u.lang = v?.lang ?? "en-IN"; if (v) u.voice = v; u.rate = own.speed; kept.add(u);
  let heard = false;
  const broken = (): void => {
    if (mine !== turn) return;
    if (v && !failed.has(v.voiceURI) && english().some(x => x !== v && !failed.has(x.voiceURI))) { failed.add(v.voiceURI); voices(); speak(); return; } // try the next voice
    failed = new Set(); voices(); pause(); toast("The voice did not start. Check your sound or connection, then press Continue");
  };
  // some browsers forget to say that they have finished
  const wait = (ms: number, then: () => void): void => { clearTimeout(guard); guard = window.setTimeout(() => { if (mine === turn) then(); }, ms); };
  u.onstart = () => { heard = true; if (!woke) { woke = true; face(); } wait(6000 + text.length * 160 / own.speed, next); };
  u.onend = () => { kept.delete(u); next(); };
  u.onerror = e => { if (mine !== turn || e.error === "interrupted" || e.error === "canceled") return; if (e.error === "not-allowed") { pause(); toast("Press Continue to hear the page"); } else broken(); };
  wait(woke ? 8000 : 15000, () => { if (!heard) broken(); });
  if (was) setTimeout(() => { if (mine === turn) synth.speak(u); }, 60); else synth.speak(u); // a voice needs a moment after being cut off
}
export function pause(): void { if (state !== "on") return; state = "paused"; hush(); face(); }
export function stop(): void { if (state !== "off") { state = "off"; hush(); clear(); face(); } lines = []; at = part = 0; }

/** Starts with the first line in view, or carries on after a pause. */
export async function listen(): Promise<void> {
  if (!synth || state === "on") return;
  if (state === "paused" && lines.length) { state = "on"; face(); speak(); return; }
  const mine = ++turn, here = `${st.tab}/${st.ch}`; state = "on"; face();
  try { lines = await gather(); } catch { if (mine === turn) { stop(); toast("The words of this chapter did not load. Check your connection and try again"); } return; }
  if (mine !== turn || state !== "on" || here !== `${st.tab}/${st.ch}`) return;
  if (!lines.length) { stop(); toast("There is nothing to read here"); return; }
  const top = roof() - 4, i = lines.findIndex(l => l.top() >= top); at = i < 0 ? lines.length - 1 : i; part = 0; handsOn = 0; speak();
}
function go(to: number): void { at = Math.max(0, Math.min(lines.length - 1, to)); part = 0; handsOn = 0; state = "on"; face(); speak(); }
/** Browsers allow speech only after a press, so one is used up here before the text has loaded. */
export const unlock = (): void => { if (synth && state === "off" && !synth.speaking) { const u = new SpeechSynthesisUtterance(" "); u.volume = 0; synth.speak(u); } };

let shown = "";
/** Shows or hides the player. Anything that changes what is on the page also ends the reading. */
export function player(on: boolean): void {
  const now = on ? `${st.tab}/${st.ch}/${st.year}` : ""; if (now !== shown) stop(); shown = now;
  dock.hidden = !on; document.documentElement.toggleAttribute("data-player", on);
  if (on && synth && st.tab === "ncert" && st.ch) void chapterText(st.ch).catch(() => { /* asked for again on Listen */ });
}

dock.addEventListener("click", e => {
  const s = hit(e, "[data-step]")?.dataset.step;
  if (s) go(at + Number(s)); else if (hit(e, "#listen")) { if (state === "on") pause(); else { unlock(); void listen(); } }
});
dock.addEventListener("change", e => {
  const t = e.target as HTMLSelectElement;
  if (t.id === "pl-speed") own.speed = SPEEDS.find(s => String(s) === t.value) ?? 1; else { own.voice = t.value; failed.delete(t.value); part = 0; }
  writeJson("neet:voice", own); if (state === "on") speak();
});
/** While listening, pressing any line reads on from there. */
view.addEventListener("click", e => {
  if (state === "off" || dock.hidden) return;
  if (hit(e, ".hit")) { pause(); return; } // opens the question
  if (hit(e, "button,a,summary")) return;
  const li = hit(e, ".note-card li, .note-card h3"), sheet = hit(e, ".sheetpage"); if (!li && !sheet) return;
  if (sheet) {
    const r = sheet.getBoundingClientRect(), y = 100 * (e.clientY - r.top) / r.height, x = 100 * (e.clientX - r.left) / r.width, i = Number(sheet.parentElement?.id.slice(2));
    void chapterText(st.ch!).then(p => { const k = (p[i] ?? []).findIndex(([, b]) => b.some(z => x >= z[0] - 1 && x <= z[0] + z[2] + 1 && y >= z[1] - 0.3 && y <= z[1] + z[3] + 0.3)); if (k >= 0) go(p.slice(0, i).reduce((n, q) => n + q.length, 0) + k); });
  } else void gather().then(ls => { lines = ls; const y = li!.getBoundingClientRect().top, k = ls.findIndex(l => Math.abs(l.top() - y) < 2); if (k >= 0) go(k); });
});
/** Keys while reading mode is on: Space plays and pauses, the arrows move by a sentence. */
export function playerKey(e: KeyboardEvent): boolean {
  if (dock.hidden || !synth) return false;
  if (e.key === " " && !(e.target instanceof Element && e.target.closest("button,a,summary"))) { if (state === "on") pause(); else { unlock(); void listen(); } return true; }
  if (state !== "off" && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { go(at + (e.key === "ArrowLeft" ? -1 : 1)); return true; }
  return false;
}
for (const n of ["wheel", "touchmove"]) addEventListener(n, () => { handsOn = Date.now(); }, { passive: true });
addEventListener("pagehide", () => { stop(); synth?.cancel(); });
