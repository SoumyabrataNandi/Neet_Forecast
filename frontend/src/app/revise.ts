import { $, all, esc, hit, maybe, one, pct, plural, readJson, writeJson } from "../lib/dom";
import { calm, count, OUT, reveal } from "../lib/motion";
import { changed } from "../lib/sync";
import type { Revision, RevisionList, RevisionState, RevisionTopic, SubjectFilter } from "../lib/types";
import { bandCls, get, ICO, math, meta, onSearch, press, searchBox, seg, st, toast, updateRevBadge, view, type Draw } from "./core";
import { readSwitch } from "./reading";
import { sourceLine } from "./source";

const DAY = 864e5, GAPS = [1, 3, 7, 21] as const;
const load = (): RevisionList => readJson<RevisionList>("neet:rev", {});
const save = (r: RevisionList): void => { writeJson("neet:rev", r); changed("neet:rev"); updateRevBadge(); };
/** Puts a topic on the revision list after a wrong answer, once per question. */
export function missed(topic: string, year: number, question: string): void {
  const r = load(), id = `${year}:${question}`, o = r[topic] ?? { n: 0, due: 0 }, seen = (o.missed ??= []);
  if (seen.includes(id)) return;
  seen.push(id); o.due = Date.now(); o.n = 0; r[topic] = o; save(r);
}
const isDue = (o?: RevisionState): boolean => !!o && o.due <= Date.now();
const when = (o: RevisionState): string => { const d = Math.ceil((o.due - Date.now()) / DAY); return d <= 0 ? "Revisit today" : d === 1 ? "Revisit tomorrow" : `Revisit in ${d} days`; };

export async function revise(): Promise<Draw> {
  const d = await get<Revision>(`/api/revise/${st.year}`), total = d.topics.reduce((t, x) => t + x.expected, 0);
  const dueCount = (r: RevisionList): number => d.topics.filter(x => isDue(r[x.id])).length;

  /** The four spaced reviews as steps, so progress is visible. */
  const steps = (o?: RevisionState): string => `<span class="steps" role="img" aria-label="${o?.n ? `${Math.min(o.n, 4)} of 4 reviews done` : "No reviews done yet"}">${GAPS.map((g, i) => `<i class="${o && o.n > i ? "on" : ""}">${g}</i>`).join("")}</span>`;
  const card = (x: RevisionTopic): string => {
    const o = load()[x.id], due = isDue(o);
    return `<article class="note-card" data-subj="${x.subject}" data-topic="${x.id}"><header><h3>${esc(x.name)}</h3><p><span>${esc(x.chapter)}</span><span>Class ${x.klass}</span><span class="pill ${bandCls(x.chance)}">${pct(x.chance)} chance</span><span>${x.asked ? `${plural(x.asked, "past question")}, last ${x.last}` : "Not asked yet"}</span></p></header>
      <ul>${x.notes.map(n => `<li${n.trap ? ' class="trap"' : ""}>${n.trap ? "<b>Common trap:</b> " : ""}${math(n.t)}</li>`).join("")}</ul>${sourceLine(x.ref ?? { level: meta.ncert ? "none" : "off" })}
      <div class="done"><button type="button" class="btn small" data-done="${x.id}">${o && !due ? "Revised again" : "Mark as revised"}</button>${steps(o)}${o ? `<span class="${due ? "due" : ""}">${when(o)}${o.missed?.length && due ? `. Missed ${plural(o.missed.length, "question")}` : ""}</span><button type="button" class="linkish" data-forget="${x.id}">Remove</button>` : ""}</div></article>`;
  };

  return () => {
    view.innerHTML = `<div class="kpi-grid"><div class="kpi"><span>Topics revised</span><strong><b id="k-done"></b> of ${d.topics.length}</strong><div class="meter" aria-hidden="true"><i id="k-bar"></i></div></div>
        <div class="kpi"><span>To revisit today</span><strong><b id="k-due"></b></strong><small id="k-say"></small></div>
        <div class="kpi"><span>Finished all four reviews</span><strong><b id="k-full"></b></strong><small>After 1, 3, 7 and 21 days</small></div></div>
      <div class="toolbar-card"><div class="tools">${seg("Show", "m", [["top", "Top 40"], ["all", "By chapter"], ["due", "Revisit"]], st.rmode)}${seg("Subject", "rs", (["All", "Biology", "Physics", "Chemistry"] as const).map(s => [s, s] as const), st.subject)}
        ${searchBox("rfind", "Search notes", "Search notes or topics", st.rfind)}<button type="button" class="btn" id="rexpand" hidden>Expand all</button><button type="button" class="btn" id="rprint">${ICO.print} Print notes</button>${readSwitch()}</div></div>
      <p class="count" role="status"></p><div id="notes"></div>`;

    const kpis = (r: RevisionList): void => {
      const done = d.topics.filter(x => r[x.id]).length, due = dueCount(r);
      count($("#k-done"), done); count($("#k-due"), due); count($("#k-full"), d.topics.filter(x => (r[x.id]?.n ?? 0) >= GAPS.length).length);
      $("#k-bar").style.setProperty("--w", String(done / Math.max(1, d.topics.length))); $("#k-say").textContent = due ? "Open Revisit to go through them" : "Nothing is waiting";
      $("[data-m=due]").textContent = due ? `Revisit (${due})` : "Revisit";
    };
    const summary = (r: RevisionList): string => `${plural(dueCount(r), "topic")} to revisit today, ${plural(Object.keys(r).length, "topic")} on your list`;
    const draw = (): void => {
      const f = st.rfind.trim().toLowerCase(), r = load(); kpis(r); press(view, "m", st.rmode); press(view, "rs", st.subject);
      let v = d.topics.filter(x => (st.subject === "All" || x.subject === st.subject) && (!f || `${x.name} ${x.chapter} ${x.notes.map(n => n.t).join(" ")}`.toLowerCase().includes(f)));
      if (st.rmode === "top" && !f) v = v.slice(0, 40);
      if (st.rmode === "due") v = v.filter(x => r[x.id]).sort((a, b) => (r[a.id]?.due ?? 0) - (r[b.id]?.due ?? 0));
      const grouped = st.rmode === "all" && !f; $("#rexpand").hidden = !(grouped && v.length); $("#rexpand").textContent = "Expand all";
      $(".count").textContent = !v.length ? "" : st.rmode === "due" ? summary(r) : `${plural(v.length, "topic")}, about ${Math.round(v.reduce((t, x) => t + x.expected, 0))} of ${Math.round(total)} expected questions`;
      const box = $("#notes");
      if (!v.length) { box.innerHTML = `<div class="empty"><p>${st.rmode === "due" ? "Nothing to revisit yet. Mark a topic as revised and it comes back after 1, 3, 7 and then 21 days. Topics you get wrong in a paper appear here once you show the answer." : "No notes match. Try another word or clear the search."}</p>${f ? '<button type="button" class="btn" id="rreset">Clear search</button>' : ""}</div>`; return; }
      if (!grouped) { box.innerHTML = `<div class="ncards">${v.map(card).join("")}</div>`; reveal(all(".note-card", box)); return; }
      const by = new Map<string, RevisionTopic[]>(); v.forEach(x => by.set(x.chapter_id, [...(by.get(x.chapter_id) ?? []), x]));
      const open = new Set(all<HTMLDetailsElement>("details.nch[open]", view).map(z => z.dataset.c)), sum = (xs: RevisionTopic[]): number => xs.reduce((t, x) => t + x.expected, 0);
      box.innerHTML = [...by].sort((a, b) => sum(b[1]) - sum(a[1])).map(([id, xs]) => `<details class="nch" data-c="${id}" ${open.has(id) ? "open" : ""}><summary><span>${esc(xs[0]?.chapter)}</span><small>${xs[0]?.subject}, ${plural(xs.length, "topic")}</small><b>${one(sum(xs))}</b></summary><div class="ncards"></div></details>`).join("");
      all<HTMLDetailsElement>("details.nch", box).forEach(z => { const fill = (): void => { const c = $(".ncards", z); if (z.open && !c.innerHTML) c.innerHTML = (by.get(z.dataset.c ?? "") ?? []).map(card).join(""); }; z.ontoggle = fill; fill(); });
    };
    const setFind = onSearch("rfind", 180, t => { st.rfind = t; draw(); }); draw();

    $(".toolbar-card").onclick = e => {
      const b = hit<HTMLButtonElement>(e, "button"); if (!b) return;
      if (b.dataset.m) { st.rmode = b.dataset.m as typeof st.rmode; draw(); }
      else if (b.dataset.rs) { st.subject = b.dataset.rs as SubjectFilter; draw(); }
      else if (b.id === "rexpand") { const ds = all<HTMLDetailsElement>("details.nch", view), open = ds.some(z => !z.open); ds.forEach(z => { z.open = open; }); b.textContent = open ? "Collapse all" : "Expand all"; }
      else if (b.id === "rprint") { all<HTMLDetailsElement>("details.nch", view).forEach(z => { z.open = true; }); setTimeout(print, 60); }
    };
    $("#notes").onclick = e => {
      if (hit(e, "#rreset")) { st.rfind = ""; setFind(""); draw(); $("#rfind").focus(); return; }
      const b = hit(e, "[data-done],[data-forget]"); if (!b) return;
      const r = load(), id = b.dataset.done ?? b.dataset.forget ?? "", x = d.topics.find(t => t.id === id), el = hit(e, ".note-card"); if (!x || !el) return;
      if (b.dataset.forget) { delete r[id]; toast("Removed from your revision list"); }
      else { const o = r[id] ?? { n: 0, due: 0 }, gap = GAPS[Math.min(o.n, GAPS.length - 1)]!; o.due = Date.now() + gap * DAY; o.n++; r[id] = o; toast(`This topic comes back in ${plural(gap, "day")}`); }
      save(r); kpis(r);
      if (st.rmode === "due" && b.dataset.forget) { draw(); $("[data-m=due]").focus(); return; }
      el.outerHTML = card(x); const now = maybe(`[data-topic="${id}"]`); if (!now) return;
      now.classList.add("seen", "still"); maybe(`[data-done="${id}"]`)?.focus({ preventScroll: true });
      if (b.dataset.done && !calm()) all(".steps .on", now).at(-1)?.animate([{ transform: "scale(1.9)", opacity: 0 }, { transform: "scale(1)", opacity: 1 }], { duration: 380, easing: OUT }); // stamped on
      if (st.rmode === "due") $(".count").textContent = summary(r);
    };
  };
}
