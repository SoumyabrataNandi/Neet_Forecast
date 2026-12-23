import { $, all, esc, hit, maybe, one, plural } from "../lib/dom";
import { reveal } from "../lib/motion";
import type { BookChapter, ChapterPages, Focus, Mark, Subject } from "../lib/types";
import { get, math, meta, onSearch, press, searchBox, seg, st, stem, view, type Draw } from "./core";
import { readSwitch } from "./reading";
import { askAgain, clearPage, creditHtml, drawPage, failedHtml, officialPdf, pageHtml } from "./book";
import { boxesHtml, openList } from "./source";

const ORDER: readonly Subject[] = ["Biology", "Physics", "Chemistry"];
const current = (): Subject => (st.subject === "All" ? "Biology" : st.subject);
const step = (v: number, max: number): number => (v <= 0 ? 0 : Math.min(4, 1 + Math.floor(v / max * 3.999)));
const strip = (c: BookChapter, max: number, link: boolean): string =>
  `<span class="strip" ${link ? "" : `role="img" aria-label="Focus by page, pages ${c.first} to ${c.last}"`}>${c.heat.map((v, i) => link
    ? `<a class="h${step(v, max)}" style="--i:${i}" href="#pg${i}" data-pg="${i}" aria-label="Page ${c.first + i}" data-tip="Page ${c.first + i}: about ${one(v)} questions expected"></a>`
    : `<i class="h${step(v, max)}" style="--i:${i}"></i>`).join("")}</span>`;
const HEAT_KEY = '<div class="legend heatkey"><span><i class="h1"></i><i class="h2"></i><i class="h3"></i><i class="h4"></i>Each square is a page. Darker means more questions expected from it.</span></div>';

export async function ncert(): Promise<Draw> {
  if (!meta.ncert) return () => { view.innerHTML = '<div class="empty"><p>The NCERT page map is missing. Download the project again to restore <b>data/ncert_map.json</b>.</p></div>'; };
  if (st.ch) return chapter(st.ch);
  const d = await get<Focus>(`/api/ncert/${st.year}`);
  return () => {
    view.innerHTML = `<div class="toolbar-card"><div class="tools">${seg("Subject", "ns", ORDER.map(s => [s, s] as const), current())}${searchBox("nfind", "Search chapters or sections", "Search a chapter or section", st.nfind)}</div></div><div id="nbody"></div>`;
    const draw = (): void => {
      const s = current(), f = st.nfind.trim().toLowerCase(); press(view, "ns", s);
      const own = d.chapters.filter(c => c.subject === s), max = Math.max(...own.flatMap(c => c.heat), 0.01);
      const cs = f ? own.filter(c => `${c.name} ${c.book} ${c.sections.map(x => `${x.s} ${x.t}`).join(" ")}`.toLowerCase().includes(f)) : own;
      if (!cs.length) { $("#nbody").innerHTML = `<div class="empty"><p>No ${s} chapters match “${esc(st.nfind)}”.</p><button type="button" class="btn" id="nreset">Clear search</button></div>`; return; }
      const top = own.flatMap(c => c.sections.map(x => ({ ...x, c }))).sort((a, b) => b.expected - a.expected).slice(0, 12), most = top[0]?.expected ?? 1;
      const books = [...new Set(cs.map(c => c.book))], out = d.outside.filter(o => o.subject === s);
      $("#nbody").innerHTML = `${f ? "" : `<section class="block"><h2>Focus here first</h2><p>These 12 sections carry about ${Math.round(top.reduce((t, x) => t + x.expected, 0))} of the ${meta.slots[s]} ${s} questions expected in ${st.year}.</p>
        <ol class="focus">${top.map((x, i) => `<li style="--w:${x.expected / most}"><span class="rank">${i + 1}</span><a href="#ncert?year=${st.year}&ch=${x.c.file}&p=${x.page}"><span class="ft">${x.s ? esc(x.s) + " " : ""}${esc(x.t)}</span><span class="fc">${esc(x.c.name)}, page ${x.printed}</span><span class="fw">${x.asked ? `${plural(x.asked, "past question")}, last in ${x.last}` : "Few past questions found"}</span></a><b>${one(x.expected)}</b></li>`).join("")}</ol></section>`}
        ${books.map((b, n) => `<section class="block"><h2>${esc(b)}</h2>${n ? "" : HEAT_KEY}<div class="chapters">${cs.filter(c => c.book === b).map(c => `<a class="chap" href="#ncert?year=${st.year}&ch=${c.file}"><span class="nm">${esc(c.name)}</span><span class="v">${one(c.expected)}</span>${strip(c, max, false)}<span class="sub">Pages ${c.first} to ${c.last}. ${c.sections[0] ? `Most weight: ${esc(c.sections[0].t)}` : ""}</span></a>`).join("")}</div></section>`).join("")}
        ${out.length ? `<p class="aside"><b>Not in the current books, about ${one(out.reduce((t, o) => t + o.expected, 0))} questions together:</b> ${out.map(o => esc(o.name)).join(", ")}. NEET still includes ${out.length > 1 ? "them" : "it"}, so use the notes in <a href="#revise?year=${st.year}">Revise</a> and an older textbook or your class material.</p>` : ""}
        <p class="aside">Numbers on the right are questions expected in ${st.year}. Page numbers follow the ${esc(d.edition)}; other printings can differ by a few pages.</p>`;
      reveal(all(".focus li, .chap"));
    };
    const setFind = onSearch("nfind", 160, t => { st.nfind = t; draw(); }); draw();
    view.onclick = e => {
      const s = hit(e, "[data-ns]")?.dataset.ns as Subject | undefined;
      if (s) { st.subject = s; draw(); } else if (hit(e, "#nreset")) { st.nfind = ""; setFind(""); draw(); $("#nfind").focus(); }
    };
  };
}

async function chapter(file: string): Promise<Draw> {
  const c = await get<ChapterPages>(`/api/ncert/${st.year}/${file}`);
  return () => {
    st.subject = c.subject;
    const max = Math.max(...c.heat, 0.01), asked = c.pages.flatMap(p => p.marks).reduce((t, m) => t + (m.kind === "asked" ? m.n : 0), 0);
    view.innerHTML = `<p class="crumb"><a href="#ncert?year=${st.year}">NCERT books</a><span>/</span><span>${esc(c.book)}</span>${meta.viewer ? readSwitch() : ""}</p>
      <div class="reader"><aside><h2>${esc(c.name)}</h2><p class="note">About ${one(c.expected)} questions expected in ${st.year}. ${plural(asked, "past question")} matched to ${meta.viewer ? "exact lines" : "a page"}.</p>
        ${strip(c, max, true)}<h3>Sections by weight</h3><ol class="secs">${c.sections.map(s => `<li><a href="#pg${s.page}" data-pg="${s.page}"><span>${s.s ? esc(s.s) + " " : ""}${esc(s.t)}</span><b>${one(s.expected)}</b><small>Page ${s.printed}${s.asked ? `, asked ${plural(s.asked, "time")}` : ""}</small></a></li>`).join("")}</ol>
        ${meta.viewer ? `<div class="legend"><span><i class="key asked"></i>Asked in past papers. Select it to see the questions.</span><span><i class="key concept"></i>Likely topic in ${st.year}, not yet asked from these lines</span></div>` : ""}</aside>
      ${meta.viewer ? pictures(c) : list(c)}</div>`;
    if (meta.viewer) lazyPages(c); else reveal(all(".pagelist article"));
    const jump = (n: number, focus = false): void => {
      const el = maybe(`#pg${n}`) ?? all("[id^=pg]", view).find(z => Number(z.id.slice(2)) >= n); if (!el) return;
      el.scrollIntoView({ block: "start" }); if (focus) { el.tabIndex = -1; el.focus({ preventScroll: true }); }
    };
    $(".reader").onclick = e => {
      const pg = hit(e, "[data-pg]")?.dataset.pg, m = hit(e, "[data-mark]")?.dataset.mark;
      if (pg) { e.preventDefault(); jump(Number(pg), true); }
      if (m) { const [i, k] = m.split(":").map(Number), p = c.pages[i!], mark = p?.marks[k!]; if (p && mark) show(c, p.printed, mark); }
    };
    if (st.pg !== null) { const to = st.pg; requestAnimationFrame(() => jump(to)); }
  };
}
/** Draws each page as it comes near and lets go of it when it is far away, so a long chapter stays light. */
function lazyPages(c: ChapterPages): void {
  const frames = all(".pages .sheetpage", view); let queue: HTMLElement[] = [], busy = 0;
  const page = (f: HTMLElement): number => frames.indexOf(f);
  const next = (): void => {
    const f = queue.shift(); if (!f || busy >= 2) { if (f) queue.unshift(f); return; } if (!f.isConnected) return; busy++;
    drawPage(f, c.file, page(f)).then(same => { f.classList.add("ready"); if (!same) { f.classList.add("moved"); $("#moved").hidden = false; } })
      .catch((e: Error) => { if (f.isConnected && e.name !== "RenderingCancelledException") { f.querySelector(".page-fail")?.remove(); f.classList.add("failed"); f.insertAdjacentHTML("beforeend", failedHtml(c.file, page(f))); $(".page-fail", f).insertAdjacentHTML("beforeend", marksHtml(c.pages[page(f)]!, page(f))); } })
      .finally(() => { busy--; next(); });
  };
  const want = (f: HTMLElement): void => { if (!queue.includes(f)) queue.push(f); next(); };
  const near = new IntersectionObserver(es => es.forEach(e => { const f = e.target as HTMLElement; if (e.isIntersecting && !f.classList.contains("ready")) want(f); else if (!e.isIntersecting) queue = queue.filter(q => q !== f); }), { rootMargin: "700px 0px" });
  const far = new IntersectionObserver(es => es.forEach(e => { if (!e.isIntersecting) clearPage(e.target as HTMLElement); }), { rootMargin: "4000px 0px" });
  frames.forEach(f => { near.observe(f); if (meta.viewer === "file") far.observe(f); });
  $(".pages").addEventListener("click", e => { const f = hit(e, "[data-again]")?.closest<HTMLElement>(".sheetpage"); if (f) { askAgain(c.file); for (const x of all(".pages .failed", view)) { x.querySelector(".page-fail")?.remove(); x.classList.remove("failed"); near.unobserve(x); near.observe(x); } } });
}
const pictures = (c: ChapterPages): string => `<div class="pages">${meta.viewer === "file" ? `<p class="aside" id="moved" hidden>NCERT has changed this file since we marked it, so the highlights are not shown. The page list on the left still works.</p>` : ""}${c.pages.map((p, i) => `<figure id="pg${i}"><figcaption>Page ${p.printed}</figcaption><div class="sheetpage" style="aspect-ratio:${p.ratio}">${pageHtml(`Page ${p.printed}, ${esc(c.name)}`)}${p.marks.map((m, k) => {
  const tag = m.kind === "asked" ? `Asked ${plural(m.n, "time")}` : m.topic, b = m.boxes;
  const x = Math.min(...b.map(z => z[0])), y = Math.min(...b.map(z => z[1])), r = Math.max(...b.map(z => z[0] + z[2])), t = Math.max(...b.map(z => z[1] + z[3]));
  return boxesHtml(b, m.kind + (m.kind === "asked" && m.n > 1 ? " more" : "")) + `<button type="button" class="hit" style="left:${x - 0.6}%;top:${y - 0.15}%;width:${r - x + 1.2}%;height:${t - y + 0.3}%" data-mark="${i}:${k}" aria-label="${esc(tag)}, page ${p.printed}" data-tip="${esc(tag)}"></button>`;
}).join("")}</div></figure>`).join("")}${meta.viewer === "file" ? `<p class="aside">These are NCERT’s own pages, read from <a href="${officialPdf(c.file, 0)}" target="_blank" rel="noopener">ncert.nic.in</a> as you scroll. The highlights are ours.</p>` : `<p class="aside">${creditHtml(c.file)}</p>`}</div>`;
/** What came from a page: past questions and likely topics, each opening its details. */
const marksHtml = (p: ChapterPages["pages"][number], i: number): string => p.marks.length ? `<ul class="marks">${p.marks.map((m, k) =>
  `<li><button type="button" class="${m.kind}" data-mark="${i}:${k}"><b>${m.kind === "asked" ? `Asked ${plural(m.n, "time")}` : `Likely in ${st.year}`}</b><span>${m.sec ? `Section ${esc(m.sec)}: ` : ""}${esc(m.kind === "asked" ? [...new Set(m.qs.map(q => q.topic))].join(", ") : m.topic)}</span></button></li>`).join("")}</ul>` : "";
/** With the page viewer switched off: what came from each page, and a link to the official PDF. */
const list = (c: ChapterPages): string => `<div class="pagelist">${c.pages.map((p, i) => (p.marks.length ? `<article id="pg${i}"><header><h3>Page ${p.printed}</h3><a class="btn small" target="_blank" rel="noopener" href="${officialPdf(c.file, i)}">Open in NCERT</a></header>${marksHtml(p, i)}</article>` : "")).join("") || '<p class="empty">No past questions are matched to a page in this chapter yet.</p>'}<p class="aside">The book itself opens on ncert.nic.in, NCERT’s own site.</p></div>`;

const show = (c: ChapterPages, printed: number, m: Mark): void => openList(m.kind === "asked" ? `Asked ${plural(m.n, "time")}` : esc(m.topic), `${esc(c.name)}, page ${printed}`, m.kind === "asked"
  ? m.qs.map(q => `<article><p class="yr">NEET ${q.years.join(", ")}. ${esc(q.topic)}</p><div class="stem">${stem(q.q)}</div><p class="ans"><b>Answer:</b> ${math(q.a)}</p></article>`).join("")
  : `<article><p>The forecast expects about ${one(m.expected)} questions on this topic in ${st.year}. No past question in our bank matched this exact place, so read the whole section.</p></article>`);
