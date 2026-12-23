/** The NCERT line under a question or note, and the textbook page viewer. */
import { $, esc, hit } from "../lib/dom";
import type { Box, PageRef, Ref } from "../lib/types";
import { askAgain, creditHtml, drawPage, failedHtml, officialPdf, pageHtml } from "./book";
import { meta, st } from "./core";

export const boxesHtml = (boxes: Box[], cls: string): string => boxes.map(b => `<i class="hl ${cls}" style="left:${b[0] - 0.6}%;top:${b[1] - 0.15}%;width:${b[2] + 1.2}%;height:${b[3] + 0.3}%"></i>`).join("");

const LEVEL = { exact: "From", related: "Related section", topic: "Read this topic in" } as const;
const WHAT = {
  exact: "Highlighted: the lines this question matches best.", related: "Highlighted: the closest passage found. The answer may be nearby in this section.",
  topic: "Highlighted: where the book covers this topic.",
} as const;
const isPage = (r: Ref | null): r is PageRef => !!r && r.level !== "none" && r.level !== "off";

export function sourceLine(r: Ref | null, warn = false): string {
  if (!r || r.level === "off") return "";
  if (!isPage(r)) return `<p class="src none"><span>No page to show: the current NCERT textbooks do not cover this topic. NEET can still ask it, so check the notes in <a href="#revise?year=${st.year}">Revise</a>.</span></p>`;
  const open = meta.viewer
    ? `<button type="button" class="btn small" data-page='${esc(JSON.stringify(r))}' ${warn && r.level === "exact" ? 'data-tip="The highlighted lines can give away the answer."' : ""}>Open page</button>`
    : `<a class="btn small" target="_blank" rel="noopener" href="${officialPdf(r.file, r.page)}" data-tip="Opens the chapter PDF on ncert.nic.in">Open in NCERT</a>`;
  return `<div class="src"><span><b>${LEVEL[r.level]}</b> NCERT ${esc(r.book)}, page ${r.printed} <span class="sec">${r.sec ? `${esc(r.sec)} ${esc(r.title)}` : esc(r.chapter)}</span></span>${open}</div>`;
}

const dialog = document.createElement("dialog"); dialog.className = "viewer"; dialog.setAttribute("aria-labelledby", "v-title"); document.body.append(dialog);
let shown: { r: PageRef; page: number } | null = null;

function openPage(r: PageRef): void {
  dialog.classList.remove("short"); shown = { r, page: r.page };
  dialog.innerHTML = `<header><div><h2 id="v-title">${esc(r.chapter)}</h2><p id="v-sub" aria-live="polite"></p></div><button type="button" class="btn small" data-v="close">Close</button></header>
    <div class="v-body" tabindex="0" aria-label="Textbook page"></div>
    <footer><button type="button" class="btn small" data-v="-1" id="v-prev" aria-keyshortcuts="ArrowLeft" title="Previous page (Left arrow)">Previous page</button><div class="v-mid"><span id="v-pgnum"></span><a class="linkish" id="v-chapter" href="#ncert">Open chapter</a></div><button type="button" class="btn small" data-v="1" aria-keyshortcuts="ArrowRight" title="Next page (Right arrow)">Next page</button></footer>`;
  draw(); if (!dialog.open) dialog.showModal();
}
/** Shows a list of questions or a short message in the same window. */
export function openList(title: string, sub: string, body: string): void {
  shown = null; dialog.classList.add("short");
  dialog.innerHTML = `<header><div><h2 id="v-title">${title}</h2><p>${sub}</p></div><button type="button" class="btn small" data-v="close">Close</button></header><div class="v-body list" tabindex="0" aria-label="Questions from this part of the page">${body}</div>`;
  if (!dialog.open) dialog.showModal();
}
function draw(): void {
  if (!shown) return;
  const { r, page } = shown, here = page === r.page, body = $(".v-body", dialog), printed = r.printed + page - r.page;
  const sub = $("#v-sub"); sub.textContent = `${r.book}, page ${printed}. ${here ? WHAT[r.level] : `The highlight is on page ${r.printed}.`}`;
  $("#v-pgnum").textContent = `Page ${printed}`; $<HTMLButtonElement>("#v-prev").disabled = page <= 0;
  $<HTMLAnchorElement>("#v-chapter").href = `#ncert?year=${st.year}&ch=${r.file}&p=${page}`;
  body.innerHTML = `<div class="sheetpage">${pageHtml(`Page ${printed} of ${esc(r.book)}`)}${here ? boxesHtml(r.boxes, r.level === "exact" ? "asked" : "concept") : ""}</div>`;
  const frame = $(".sheetpage", body), top = r.boxes[0]?.[1] ?? 0; body.scrollTop = 0;
  if (meta.viewer === "image") body.insertAdjacentHTML("beforeend", `<p class="aside">${creditHtml(r.file)}</p>`);
  drawPage(frame, r.file, page).then(same => {
    if (!frame.isConnected) return; frame.classList.add("ready"); frame.classList.toggle("moved", !same);
    if (here && !same) sub.textContent = `${r.book}, page ${printed}. NCERT has changed this file since we marked it, so the highlight is not shown.`;
    body.scrollTop = here && same ? Math.max(0, frame.offsetHeight * top / 100 - body.clientHeight / 3) : 0;
  }).catch((e: Error) => { if (frame.isConnected && e.name !== "RenderingCancelledException") body.innerHTML = /Invalid page/.test(e.message) ? '<p class="empty">The chapter ends here. Go back one page.</p>' : failedHtml(r.file, page); });
}
const turn = (by: number): void => { if (shown && shown.page + by >= 0) { shown.page += by; draw(); } };

dialog.addEventListener("click", e => {
  if (e.target === dialog || hit(e, "#v-chapter")) { dialog.close(); return; }
  if (hit(e, "[data-again]")) { if (shown) askAgain(shown.r.file); draw(); return; }
  const v = hit(e, "[data-v]")?.dataset.v; if (v === "close") dialog.close(); else if (v) turn(Number(v));
});
dialog.addEventListener("keydown", e => { const by = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0; if (by && shown) { e.preventDefault(); turn(by); } });
document.addEventListener("click", e => { const page = hit(e, "[data-page]")?.dataset.page; if (page) openPage(JSON.parse(page) as PageRef); });
