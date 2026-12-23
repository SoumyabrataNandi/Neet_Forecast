import { $, all, esc, hit, pct } from "../lib/dom";
import { count, reveal } from "../lib/motion";
import type { ChapterWeight, Forecast, SubjectFilter } from "../lib/types";
import { color, FILTERS, get, onSearch, press, searchBox, seg, st, SUBJECTS, view, type Draw, type Sort } from "./core";

const SORTS: Record<Sort, string> = { weight: "Most questions first", alpha: "A to Z", k11: "Class 11 first", k12: "Class 12 first" };

export async function weightage(): Promise<Draw> {
  const d = await get<Forecast>(`/api/forecast/${st.year}`);
  return () => {
    const max = Math.max(...d.chapters.map(c => c.expected)), high = Math.max(...d.chapters.flatMap(c => c.history)), top = d.chapters[0], half = d.chapters.reduce((a, c) => (a.sum >= 90 ? a : { sum: a.sum + c.expected, n: a.n + 1 }), { sum: 0, n: 0 }).n;
    view.innerHTML = `<div class="kpi-grid">
        <div class="kpi"><span>Chapters that carry half the paper</span><strong><b id="w-half"></b> of ${d.chapters.length}</strong><small>90 of the 180 questions</small></div>
        <div class="kpi"><span>Heaviest chapter</span><strong class="long">${esc(top?.name ?? "")}</strong><small>${top ? `${top.subject}, about ${top.expected.toFixed(1)} questions` : ""}</small></div>
        <div class="kpi"><span>Past papers counted</span><strong><b id="w-years"></b></strong><small>${d.years[0]} to ${d.years.at(-1)}</small></div></div>
      <div class="toolbar-card"><div class="tools">${seg("Subject", "ws", FILTERS.map(s => [s, s] as const), st.wsubj)}${searchBox("wfind", "Search chapters or topics", "Search a chapter or topic", st.wfind)}
        <select id="wsort" class="btn" aria-label="Sort chapters">${(Object.keys(SORTS) as Sort[]).map(k => `<option value="${k}" ${st.wsort === k ? "selected" : ""}>${SORTS[k]}</option>`).join("")}</select><button type="button" class="btn" id="wexpand">Expand all</button></div></div>
      <div id="wcols" class="cols"></div>`;
    count($("#w-half"), half); count($("#w-years"), d.years.length);

    const by = (a: ChapterWeight, b: ChapterWeight): number => {
      const w = b.expected - a.expected, k = Number(a.klass) - Number(b.klass);
      return st.wsort === "alpha" ? a.name.localeCompare(b.name) : st.wsort === "k11" ? k || w : st.wsort === "k12" ? -k || w : w;
    };
    const row = (c: ChapterWeight, i: number): string => `<details class="ch" style="--i:${Math.min(i, 14)}"><summary><span class="nm">${esc(c.name)} <span class="kl">Class ${c.klass}</span></span><span class="v">${c.expected.toFixed(1)}</span><span class="bar"><i style="--w:${c.expected / max};background:${color(c.subject)}"></i></span></summary>
      <div class="more"><div class="hist" role="img" aria-label="Questions per year: ${d.years.map((y, k) => `${y}: ${c.history[k]}`).join(", ")}">${c.history.map((h, k) => `<i data-tip="${d.years[k]}: ${h} questions" style="--i:${k};height:${Math.max(h / high * 100, 2)}%;background:${color(c.subject)}"></i>`).join("")}</div><div class="axis"><span>${d.years[0]}</span><span>questions per year</span><span>${d.years.at(-1)}</span></div>
      <table><thead><tr><th>Topic</th><th>Expected</th><th>Chance</th><th>Seen</th></tr></thead><tbody>${c.topics.map(t => `<tr><td>${esc(t.name)}</td><td>${t.expected.toFixed(1)}</td><td>${pct(t.chance)}</td><td>${t.seen}/${d.years.length}</td></tr>`).join("")}</tbody></table>
      <div class="ch-foot"><a class="btn small" href="#paper?year=${st.year}&q=${encodeURIComponent(c.name)}">Practise in the paper</a></div></div></details>`;
    const draw = (): void => {
      const f = st.wfind.trim().toLowerCase(); press(view, "ws", st.wsubj);
      $("#wcols").innerHTML = (st.wsubj === "All" ? SUBJECTS : [st.wsubj]).map(s => {
        const cs = d.chapters.filter(c => c.subject === s && (!f || `${c.name} ${c.topics.map(t => t.name).join(" ")}`.toLowerCase().includes(f))).sort(by); if (!cs.length) return "";
        return `<section class="subj-panel" data-subj="${s}"><h3>${s}<span class="sp-tot">${cs.reduce((a, c) => a + c.expected, 0).toFixed(0)} questions</span></h3>${cs.map(row).join("")}</section>`;
      }).join("") || `<div class="empty"><p>No chapters or topics match “${esc(st.wfind)}”.</p><button type="button" class="btn" id="wreset">Clear search</button></div>`;
      $("#wexpand").textContent = "Expand all"; reveal(all(".subj-panel"));
    };
    const setFind = onSearch("wfind", 160, t => { st.wfind = t; draw(); }); draw();
    view.onclick = e => {
      const s = hit(e, "[data-ws]")?.dataset.ws as SubjectFilter | undefined, x = hit(e, "#wexpand");
      if (s) { st.wsubj = s; draw(); }
      else if (hit(e, "#wreset")) { st.wfind = ""; setFind(""); draw(); $("#wfind").focus(); }
      else if (x) { const ds = all<HTMLDetailsElement>("details.ch", view), open = ds.some(z => !z.open); ds.forEach(z => { z.open = open; }); x.textContent = open ? "Collapse all" : "Expand all"; }
    };
    $<HTMLSelectElement>("#wsort").addEventListener("change", e => { st.wsort = (e.target as HTMLSelectElement).value as Sort; draw(); });
  };
}
