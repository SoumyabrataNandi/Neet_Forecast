import "katex/dist/katex.min.css";
import "../styles/app.css";
import { $, all, hit } from "../lib/dom";
import { Field } from "../field/field";
import type { Formation } from "../field/formations";
import { calm, odometer, swap } from "../lib/motion";
import { setPref } from "../lib/prefs";
import { account, start, whenRefreshed } from "../lib/sync";
import type { Meta } from "../lib/types";
import { sawTab } from "../lib/beat";
import { accuracy } from "./accuracy";
import { askSignIn, get, go, guest, meta, outdated, setMeta, st, TABS, toast, updateRevBadge, view, type Draw, type Tab } from "./core";
import { ncert } from "./ncert";
import { paper } from "./paper";
import { revise } from "./revise";
import { resetTimer, stopTimer } from "./timer";
import { weightage } from "./weightage";

const LOAD: Record<Tab, () => Promise<Draw>> = { paper, weightage, ncert, revise, accuracy };
const PICTURE: Record<Tab, Formation> = { paper: "ribbon", weightage: "sheet", ncert: "page", revise: "orbits", accuracy: "half" };
const WHAT: Record<Exclude<Tab, "accuracy">, () => string> = {
  paper: () => (st.variant ? `predicted paper, set ${st.variant + 1}` : "predicted paper"), weightage: () => "expected weightage", ncert: () => "in your NCERT books", revise: () => "quick revision",
};
const LEDE: Record<Tab, () => string> = {
  paper: () => '180 practice questions on the topics most likely to appear. It forecasts <b>topics, not the exact questions</b>: about half of the real 2025 and 2026 papers matched, and no question matched word for word. <a href="#accuracy">See the test</a>',
  weightage: () => `How many of the 180 questions each chapter is likely to carry, based on papers from ${meta.history_from} to ${Math.min(st.year - 1, meta.trained_through)}. Open a chapter to see its topics.`,
  ncert: () => `Where in the textbooks to spend your time. Sections are ranked by how many questions they are likely to bring, ${meta.viewer ? "and the lines past papers were set from are highlighted on the page." : "with the past questions that came from each page."}`,
  revise: () => "Short notes on every topic, most likely first. Mark a topic as revised and it comes back after 1, 3, 7 and 21 days.",
  accuracy: () => "The model learned only from papers up to 2024. Its 2025 and 2026 predictions were locked before either real paper was opened, then scored once.",
};
const field = new Field($<HTMLCanvasElement>("#sky"), "ribbon", { count: 420, shade: true, enter: true, frame: (w, h) => (w < 760 ? { x: 0, y: 14, w, h: h - 20 } : { x: w * 0.58, y: 0, w: w * 0.42, h }) });

/* ---------- header ---------- */
const nav = $("nav"), pill = $(".nav-pill");
function header(): void {
  let current: HTMLElement | null = null;
  all<HTMLAnchorElement>("a", nav).forEach(a => {
    if (a.dataset.tab === st.tab) { a.setAttribute("aria-current", "page"); current = a; } else a.removeAttribute("aria-current");
    if (a.dataset.tab !== "accuracy") a.href = `#${a.dataset.tab}?year=${st.year}`;
  });
  movePill(current); updateRevBadge();
  const acc = st.tab === "accuracy", year = $("#h-year");
  $("#year-form").hidden = acc; const input = $<HTMLInputElement>("#year"); input.value = String(st.year); input.min = String(meta.first); input.max = String(meta.last);
  $("#yc-range").textContent = `${meta.first} to ${meta.last}`; $("#h-name").textContent = acc ? "How accurate is it?" : "NEET "; year.hidden = acc; if (!acc) odometer(year, st.year);
  $("#h-what").textContent = st.tab === "accuracy" ? "" : WHAT[st.tab](); $("#lede").innerHTML = LEDE[st.tab]();
  document.title = acc ? "Accuracy · NEET Forecast" : `NEET ${st.year} · NEET Forecast`;
  $("#quick").innerHTML = [2025, 2026, 2027, 2028, 2029].map(y => `<button type="button" data-y="${y}" aria-pressed="${y === st.year}">${y}</button>`).join("");
}
function movePill(a: HTMLElement | null): void { if (a) { pill.style.setProperty("--x", `${a.offsetLeft}px`); pill.style.setProperty("--w", String(a.offsetWidth)); pill.classList.add("on"); } }
new ResizeObserver(() => movePill(nav.querySelector<HTMLElement>("[aria-current]"))).observe(nav);

function accountLink(): void {
  const a = $<HTMLAnchorElement>("#acct-link"); a.hidden = !account.accounts; if (a.hidden) return;
  if (!account.user) { a.href = "/signin?next=%2Fapp"; a.textContent = "Sign in"; return; }
  const n = account.user.name, avatar = document.createElement("span"), name = document.createElement("span");
  avatar.className = "avatar"; avatar.ariaHidden = "true"; avatar.textContent = ([...n][0] ?? "").toUpperCase(); name.className = "acct-name"; name.textContent = n.split(" ")[0] ?? n; a.replaceChildren(avatar, name); a.setAttribute("aria-label", `Account: ${n}`);
}

/* ---------- router ---------- */
/** Reloads to get the current scripts, at most once a minute. Returns true when it just did, and the page should carry on as it is. */
function renewed(): boolean {
  try { const last = Number(sessionStorage.getItem("neet:renewed")); if (Date.now() - last < 60000) return true; sessionStorage.setItem("neet:renewed", String(Date.now())); } catch { return true; }
  location.reload(); return false;
}
addEventListener("vite:preloadError", () => { if (navigator.onLine) renewed(); }); // a script of the old version is gone from the server
history.scrollRestoration = "manual"; // a section always opens at its top, however it was reached
document.addEventListener("click", e => { // choosing the section you are already in changes no address, so nothing would move
  const a = hit<HTMLAnchorElement>(e, 'a[href^="#"]'); if (a && a.getAttribute("href") === location.hash) scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" });
  else if (a?.dataset.tab && a.dataset.tab === st.tab && !st.ch) { e.preventDefault(); scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" }); }
});
let token = 0, drawn = "";
async function render(): Promise<void> {
  const t = ++token, place = `${st.tab}|${st.ch ?? ""}`, moved = place !== drawn; view.onclick = null; if (st.tab !== "paper") stopTimer();
  field.play(PICTURE[st.tab]); sawTab(st.tab);
  const slow = setTimeout(() => { if (t === token) view.innerHTML = '<div class="skel"></div><div class="skel"></div><div class="skel"></div>'; }, 250);
  try {
    const draw = await LOAD[st.tab](); clearTimeout(slow); if (t !== token) return;
    const update = (): void => { header(); draw(); if (moved && drawn) scrollTo(0, 0); drawn = place; };
    if (drawn) await swap(update, moved ? "tab" : "set"); else update();
  } catch (e) {
    clearTimeout(slow); if (t !== token) return; console.error(e); header();
    view.innerHTML = '<div class="empty"><p>The forecast could not be loaded. Check your connection, then try again.</p><button type="button" class="btn" id="retry">Try again</button></div>'; $("#retry").onclick = () => void render();
  }
}
function route(): void {
  const [tab = "", q = ""] = location.hash.slice(1).split("?"), p = new URLSearchParams(q), y = parseInt(p.get("year") ?? "", 10), v = parseInt(p.get("set") ?? "", 10), find = p.get("q"), ch = p.get("ch") ?? "", pg = p.get("p");
  if (guest() && tab !== "accuracy") { askSignIn(); return; }
  const year = y >= meta.first && y <= meta.last ? y : st.year, variant = v >= 1 && v <= 10 ? v - 1 : 0;
  if (year !== st.year || variant !== st.variant) { st.show = false; st.revealed.clear(); st.status = "all"; resetTimer(); if (drawn) field.scatter(); } // a new paper: the bubbles are dealt again
  if (find !== null) { st.find = find; st.subject = "All"; st.status = "all"; }
  Object.assign(st, { tab: (TABS as readonly string[]).includes(tab) ? tab : "paper", year, variant, ch: /^[a-z]{4}\d{3}$/.test(ch) ? ch : null, pg: pg === null ? null : parseInt(pg, 10) || 0 });
  void render();
}
addEventListener("hashchange", () => {
  if (location.hash && !/^#(paper|weightage|ncert|revise|accuracy)/.test(location.hash)) return;
  if (outdated && !renewed()) return; // answers are saved, so moving to another section is a safe moment to reload
  const before = st.tab + (st.ch ?? ""); route(); if (before !== st.tab + (st.ch ?? "")) $("#main").focus({ preventScroll: true });
});

/* ---------- year ---------- */
$("#year-form").addEventListener("submit", e => {
  e.preventDefault(); const i = $<HTMLInputElement>("#year"), y = Number(i.value), ok = Number.isInteger(y) && y >= meta.first && y <= meta.last;
  $("#year-msg").textContent = ok ? "" : `Enter a year from ${meta.first} to ${meta.last}.`; i.setAttribute("aria-invalid", String(!ok)); if (ok) go(st.tab, y, 0, st.ch); else i.focus();
});
$("#quick").addEventListener("click", e => { const y = hit(e, "[data-y]")?.dataset.y; if (y) { $("#year-msg").textContent = ""; $("#year").removeAttribute("aria-invalid"); go(st.tab, Number(y), 0, st.ch); } });

/* ---------- theme panel ---------- */
const themeBtn = $<HTMLButtonElement>("#theme-btn"), panel = $("#theme-panel");
function openTheme(open: boolean, back = false): void {
  panel.hidden = !open; themeBtn.setAttribute("aria-expanded", String(open));
  if (open) (panel.querySelector<HTMLElement>('[data-set-theme][aria-pressed="true"]') ?? panel).focus({ preventScroll: true }); else if (back) themeBtn.focus({ preventScroll: true });
}
themeBtn.addEventListener("click", () => openTheme(Boolean(panel.hidden)));
$("#footer-theme").addEventListener("click", () => { scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" }); setTimeout(() => openTheme(true), 260); });
panel.addEventListener("click", e => {
  const b = hit(e, "button"); if (!b) return; const { setMode, setTheme, setScale } = b.dataset;
  const said = setMode ? ["Appearance", setPref("mode", setMode, b)] : setTheme ? ["Theme", setPref("theme", setTheme, b)] : setScale ? ["Text size", setPref("scale", setScale)] : null;
  if (said?.[1]) toast(said.join(": "));
});
document.addEventListener("click", e => { if (!panel.hidden && e.target instanceof Node && !panel.contains(e.target) && !themeBtn.contains(e.target)) openTheme(false); });

/* ---------- scrolling and tooltips ---------- */
const toTop = $("#to-top"), bar = $("#top"), up = (): void => scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" });
addEventListener("scroll", () => { bar.classList.toggle("scrolled", scrollY > 8); toTop.classList.toggle("on", scrollY > 700); tip.hidden = true; }, { passive: true });
toTop.addEventListener("click", up); $("#footer-top").addEventListener("click", up);
const tip = $("#tip");
const showTip = (e: Event): void => {
  const t = hit(e, "[data-tip]"); if (!t) { tip.hidden = true; return; }
  tip.textContent = t.dataset.tip ?? ""; tip.hidden = false; const r = t.getBoundingClientRect(), above = r.top > tip.offsetHeight + 12;
  tip.style.left = `${Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, r.left + r.width / 2 - tip.offsetWidth / 2))}px`; tip.style.top = `${above ? r.top - tip.offsetHeight - 8 : r.bottom + 8}px`; tip.style.transformOrigin = above ? "bottom" : "top";
};
document.addEventListener("mouseover", showTip); document.addEventListener("focusin", showTip);
document.addEventListener("keydown", e => { if (e.key === "Escape") { tip.hidden = true; if (!panel.hidden) openTheme(false, true); } });

whenRefreshed(() => { updateRevBadge(); if (st.tab === "paper" || st.tab === "revise") void render(); });
Promise.all([get<Meta>("/api/meta"), start()]).then(([m]) => { accountLink(); setMeta(m); st.year = m.default; route(); })
  .catch(() => { view.innerHTML = '<div class="empty"><p>The forecast could not be loaded. Check your connection and reload this page.</p></div>'; });
