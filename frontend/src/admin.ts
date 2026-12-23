/** The owner's screen: who uses the site, what they use, and how fast it is. The server refuses everyone else. */
import "./site";
import "./styles/admin.css";
import { $, all, esc, hit, plural } from "./lib/dom";

interface Row { name: string; n: number; p75?: number | null }
interface Summary {
  days: number; mail: boolean; viewer: string; users: { total: number; new: number; before: number; unconfirmed: number }; active: { today: number; week: number; month: number };
  series: { day: string; signups: number; active: number; views: number }[]; load: number | null; pages: Row[]; tabs: Row[]; calls: Row[]; errors: Row[];
}
interface Person { id: string; name: string; email: string; joined: string; seen: string | null; confirmed: boolean; admin: boolean; answered: number; papers: number; revised: number }
interface People { total: number; page: number; size: number; users: Person[] }
interface Detail { days: string[]; papers: { year: number; set: number; answered: number; right: number; at: string }[] }

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api/admin/${path}`);
  if (r.status === 401) { location.replace("/signin?next=%2Fadmin"); await new Promise(() => { /* the page is leaving */ }); }
  if (!r.ok) throw new Error(r.status === 403 ? "owner" : String(r.status));
  return r.json() as Promise<T>;
}
const num = (n: number): string => n.toLocaleString("en-IN");
const date = (s: string, year = false): string => new Date(s.length === 10 ? `${s}T12:00:00` : s).toLocaleDateString("en-IN", { day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}) });
const time = (ms: number | null | undefined): string => (ms == null ? "No data" : ms >= 60000 ? "Over 8 s" : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`);
function ago(s: string | null): string {
  if (!s) return "Not yet"; const m = (Date.now() - Date.parse(s)) / 60000;
  return m < 15 ? "Just now" : m < 60 ? `${Math.round(m)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : m < 43200 ? `${plural(Math.round(m / 1440), "day")} ago` : date(s, true);
}
/** Google's limits for how soon the main content should appear. */
const verdict = (ms: number | null | undefined): string => (ms == null ? "" : ms <= 2500 ? '<span class="pill high">Good</span>' : ms <= 4000 ? '<span class="pill warn">Could be faster</span>' : '<span class="pill slow">Slow</span>');
const PAGE: Record<string, string> = { "/": "Landing page", "/app": "Study tools", "/signin": "Sign in", "/signup": "Create account", "/verify": "Confirm email", "/reset": "New password", "/account": "Account", "/privacy": "Privacy", "/terms": "Terms" };
const TAB: Record<string, string> = { paper: "Paper", weightage: "Weightage", ncert: "NCERT books", revise: "Revise", accuracy: "Accuracy" };
const CALL: Record<string, string> = { paper: "Question paper", answers: "Answers", forecast: "Weightage", ncert: "NCERT chapter list", "ncert-page": "Textbook picture", "ncert-file": "Textbook page from NCERT", revise: "Revision notes", backtest: "Accuracy results", progress: "Saving progress", meta: "Start-up details", preview: "Landing page forecast", auth: "Sign-in and account" };

function columns(s: Summary, key: "active" | "signups" | "views", title: string, unit: string): string {
  const v = s.series.map(d => d[key]), max = Math.max(...v, 1), total = v.reduce((a, b) => a + b, 0), last = s.series.length - 1;
  const lead = key === "active" ? `Busiest day: ${num(Math.max(...v))}` : `${num(total)} in ${s.days} days`;
  return `<figure class="cols"><figcaption><b>${title}</b><span>${lead}</span></figcaption><div class="plot" role="img" aria-label="${title} per day. ${lead}."><span class="top-line">${num(max)}</span>${s.series.map((d, i) => `<i data-tip="${date(d.day)}: ${plural(d[key], unit)}" style="--h:${d[key] / max}" ${i === last ? 'class="now"' : ""}></i>`).join("")}</div><div class="axis"><span>${date(s.series[0]!.day)}</span><span>Today</span></div></figure>`;
}
const bars = (rows: Row[], names: Record<string, string>): string => { const max = Math.max(...rows.map(r => r.n), 1); return `<ul class="hbars">${rows.map(r => `<li><span>${esc(names[r.name] ?? r.name)}</span><i style="--w:${r.n / max}"></i><b>${num(r.n)}</b></li>`).join("")}</ul>`; };
const table = (rows: Row[], names: Record<string, string>, head: string, word: string, judged: boolean): string => `<table class="plain"><thead><tr><th>${head}</th><th>${word}</th><th>3 in 4 within</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(names[r.name] ?? r.name)}</td><td>${num(r.n)}</td><td>${judged ? verdict(r.p75) : ""} ${time(r.p75)}</td></tr>`).join("")}</tbody></table>`;
const none = (text: string): string => `<p class="none">${text}</p>`;

function overview(s: Summary): void {
  $("#notes").innerHTML = s.mail ? "" : '<div class="ad-note"><b>Email is not set up, so addresses are not being confirmed.</b> New accounts only get a check that the domain can receive mail. Add the SMTP settings listed in the README to send codes.</div>';
  const u = s.users, change = u.new - u.before;
  $("#overview").innerHTML = `
    <dl class="ad-stats"><div class="lead"><dt>people have an account</dt><dd>${num(u.total)}</dd><p>${u.new ? `${num(u.new)} joined in the last ${s.days} days, ${change === 0 ? "the same as" : `${num(Math.abs(change))} ${change > 0 ? "more" : "fewer"} than`} the ${s.days} days before` : `Nobody joined in the last ${s.days} days`}${u.unconfirmed ? `. ${num(u.unconfirmed)} without a confirmed email` : ""}.</p></div>
      <div><dt>here today</dt><dd>${num(s.active.today)}</dd></div><div><dt>in the last 7 days</dt><dd>${num(s.active.week)}</dd></div><div><dt>in the last 30 days</dt><dd>${num(s.active.month)}</dd></div>
      <div><dt>3 in 4 pages appear within</dt><dd class="t">${time(s.load)}</dd>${verdict(s.load)}</div></dl>
    <section class="ad-charts" aria-label="Day by day">${columns(s, "active", "Signed-in people", "person").replaceAll("persons", "people")}${columns(s, "signups", "New accounts", "new account")}${columns(s, "views", "Page visits", "visit")}</section>
    <details class="ad-table"><summary>Show these numbers as a table</summary><div class="scroll"><table class="plain"><thead><tr><th>Day</th><th>Signed-in people</th><th>New accounts</th><th>Page visits</th></tr></thead><tbody>${[...s.series].reverse().map(d => `<tr><td>${date(d.day, true)}</td><td>${d.active}</td><td>${d.signups}</td><td>${d.views}</td></tr>`).join("")}</tbody></table></div></details>
    <div class="ad-two"><section><h2>Sections opened</h2>${s.tabs.length ? bars(s.tabs, TAB) : none("Nobody has opened the study tools in this period.")}
        <h2>Requests that failed</h2>${s.errors.length ? bars(s.errors, {}) : none("None in this period.")}</section>
      <section><h2>Page speed</h2>${s.pages.length ? table(s.pages, PAGE, "Page", "Visits", true) : none("No visits counted yet. A visit is counted when somebody leaves a page.")}</section>
      <section><h2>Server speed</h2>${s.calls.length ? table(s.calls, CALL, "Request", "Times", false) : none("No requests counted yet.")}</section></div>`;
  $("#overview").removeAttribute("aria-busy");
}

/* ---------- people ---------- */
const q = { find: "", sort: "seen", page: 0 }; let turn = 0;
async function people(): Promise<void> {
  const mine = ++turn, d = await get<People>(`users?${new URLSearchParams({ q: q.find, sort: q.sort, page: String(q.page) })}`); if (mine !== turn) return;
  $("#how-many").textContent = num(d.total); const from = d.page * d.size;
  $("#rows").innerHTML = d.users.map(p => `<tr><td><button type="button" class="linkish" data-id="${p.id}" data-name="${esc(p.name)}" data-email="${esc(p.email)}">${esc(p.name)}</button>${p.admin ? ' <span class="pill med">Admin</span>' : ""}</td><td>${esc(p.email)}${p.confirmed ? "" : ' <span class="pill warn">Not confirmed</span>'}</td><td>${ago(p.seen)}</td><td>${date(p.joined, true)}</td><td>${num(p.answered)}</td><td>${p.papers}</td><td>${p.revised}</td></tr>`).join("") || `<tr><td colspan="7">${q.find ? `Nobody matches “${esc(q.find)}”.` : "Nobody has signed up yet."}</td></tr>`;
  $("#range").textContent = d.total ? `${from + 1} to ${from + d.users.length} of ${num(d.total)}` : ""; $<HTMLButtonElement>("#prev").disabled = !d.page; $<HTMLButtonElement>("#next").disabled = from + d.size >= d.total;
  $("#people").hidden = false;
}
const failed = (e: unknown): void => {
  $("#people").hidden = true; const owner = e instanceof Error && e.message === "owner"; console.error(e);
  $("#overview").innerHTML = owner ? '<div class="empty"><p>This page is only for the site’s owner.</p><a class="btn" href="/app">Go to my papers</a></div>' : '<div class="empty"><p>The numbers could not be loaded. Check your connection, then try again.</p><button type="button" class="btn" id="retry">Try again</button></div>';
};
const load = (days = Number($("#period [aria-pressed=true]").dataset.days)): Promise<void> => get<Summary>(`summary?days=${days}`).then(overview).then(people).catch(failed);

$("#period").addEventListener("click", e => { const b = hit(e, "[data-days]"); if (!b) return; all("#period button").forEach(x => x.setAttribute("aria-pressed", String(x === b))); void load(); });
$("#overview").addEventListener("click", e => { if (hit(e, "#retry")) void load(); });
let typing: number | undefined;
$<HTMLInputElement>("#find").addEventListener("input", e => { clearTimeout(typing); typing = window.setTimeout(() => { q.find = (e.target as HTMLInputElement).value; q.page = 0; people().catch(failed); }, 220); });
$("#prev").addEventListener("click", () => { q.page--; people().catch(failed); }); $("#next").addEventListener("click", () => { q.page++; people().catch(failed); });

const dialog = $<HTMLDialogElement>("#person");
async function open(b: HTMLElement): Promise<void> {
  const { id = "", name = "", email = "" } = b.dataset;
  dialog.innerHTML = `<header><div><h2 id="p-name">${esc(name)}</h2><p>${esc(email)}</p></div><button type="button" class="btn small" data-close>Close</button></header><div class="v-body list" tabindex="0" aria-label="Activity"><p class="none">Loading…</p></div>`; dialog.showModal();
  const body = $(".v-body", dialog);
  try {
    const d = await get<Detail>(`users/${id}`), here = new Set(d.days), now = new Date();
    const grid = Array.from({ length: 91 }, (_, i) => { const x = new Date(now); x.setDate(x.getDate() - 90 + i); const k = `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; return `<i class="${here.has(k) ? "on" : ""}" data-tip="${date(k)}: ${here.has(k) ? "used the site" : "not here"}"></i>`; }).join("");
    body.innerHTML = `<h3>${plural(d.days.length, "day")} on the site in the last 90</h3><div class="days" role="img" aria-label="${plural(d.days.length, "active day")}">${grid}</div><h3>Papers</h3>${d.papers.length ? `<table class="plain"><thead><tr><th>Paper</th><th>Answered</th><th>Right</th><th>Last saved</th></tr></thead><tbody>${d.papers.map(p => `<tr><td>NEET ${p.year}, set ${p.set}</td><td>${p.answered} of 180</td><td>${p.right}${p.answered ? ` (${Math.round(100 * p.right / p.answered)}%)` : ""}</td><td>${ago(p.at)}</td></tr>`).join("")}</tbody></table>` : none("No answers saved yet.")}`;
  } catch { body.innerHTML = none("This could not be loaded. Close it and try again."); }
}
dialog.addEventListener("click", e => { if (e.target === dialog || hit(e, "[data-close]")) dialog.close(); });
$("#people").addEventListener("click", e => {
  const who = hit(e, "[data-id]"), sort = hit(e, "[data-sort]"); if (who) void open(who);
  if (sort) { q.sort = sort.dataset.sort ?? "seen"; q.page = 0; all("#people [data-sort]").forEach(b => b.closest("th")!.setAttribute("aria-sort", b === sort ? (q.sort === "name" ? "ascending" : "descending") : "none")); people().catch(failed); }
});

const tip = $("#tip");
document.addEventListener("mouseover", e => {
  const t = hit(e, "[data-tip]"); tip.hidden = !t; if (!t) return; if (dialog.open) dialog.append(tip); else document.body.append(tip);
  tip.textContent = t.dataset.tip ?? ""; const r = t.getBoundingClientRect(); tip.style.left = `${Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, r.left + r.width / 2 - tip.offsetWidth / 2))}px`; tip.style.top = `${r.top - tip.offsetHeight - 8}px`;
});
void load();
