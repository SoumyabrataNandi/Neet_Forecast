/** Draws a textbook page inside the app: a picture made on this computer, or NCERT's own PDF read a piece at a time through the site. */
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?worker&url";
import { maybe } from "../lib/dom";
import { meta } from "./core";

const PIECE = 1048576; // large pieces, because each new request to NCERT may have to wait
interface Book { doc: Promise<PDFDocumentProxy>; /** the highlights were measured on this same file */ same: boolean; close: () => void }
const books = new Map<string, Book>();
const down = new Map<string, number>(); // chapters NCERT did not send, and when: the other pages then say so at once
export const askAgain = (file: string): void => { down.delete(file); };
let active = 0; const queue: (() => void)[] = [];
/** Two requests at a time: more would only make NCERT's server slower to answer. */
async function turn<T>(work: () => Promise<T>): Promise<T> {
  if (active >= 2) await new Promise<void>(r => queue.push(r)); active++;
  try { return await work(); } finally { active--; queue.shift()?.(); }
}
const pause = (ms: number): Promise<void> => new Promise(r => setTimeout(r, ms));

async function piece(file: string, from: number, to: number): Promise<{ data: Uint8Array; size: number; same: boolean }> {
  for (let go = 0; ; go++) {
    try {
      const r = await turn(() => fetch(`/api/ncert-file/${file}?from=${from}&to=${to}`));
      if (r.ok) return { data: new Uint8Array(await r.arrayBuffer()), size: Number(r.headers.get("X-Size")), same: r.headers.get("X-Same-Edition") !== "0" };
      if (r.status !== 502 || go > 0) throw new Error(String(r.status));
    } catch (e) { if (go > 0 || (e instanceof Error && /^4\d\d$/.test(e.message))) throw e; }
    await pause(500 * (go + 1));
  }
}
function open(file: string): Book {
  const had = books.get(file); if (had) { books.delete(file); books.set(file, had); return had; }
  if (Date.now() - (down.get(file) ?? 0) < 60000) { const doc = Promise.reject<PDFDocumentProxy>(new Error("502")); return { same: true, doc, close: () => { /* nothing to close */ } }; }
  let task: { destroy: () => Promise<void> } | null = null;
  const book = { same: true, close: () => { void task?.destroy(); } } as Book;
  book.doc = (async () => {
    const [lib, first] = await Promise.all([import("pdfjs-dist"), piece(file, 0, PIECE)]);
    book.same = first.same; lib.GlobalWorkerOptions.workerSrc = workerUrl;
    const range = new lib.PDFDataRangeTransport(first.size, first.data);
    const failed: { stop: (e: Error) => void } = { stop: () => { /* set below */ } }, broken = new Promise<never>((_, no) => { failed.stop = no; }); broken.catch(() => { /* reported through the page */ });
    range.requestDataRange = (from: number, to: number): void => {
      // neighbouring pieces are read at the same time
      const cuts: number[] = []; for (let a = from; a < to; a += PIECE) cuts.push(a);
      Promise.all(cuts.map(a => piece(file, a, Math.min(to, a + PIECE)))).then(ps => {
        const all = new Uint8Array(ps.reduce((n, p) => n + p.data.length, 0)); let at = 0; for (const p of ps) { all.set(p.data, at); at += p.data.length; }
        range.onDataRange(from, all);
      }).catch((e: Error) => { books.delete(file); failed.stop(e); void task?.destroy(); });
    };
    const t = lib.getDocument({ range, rangeChunkSize: PIECE, disableAutoFetch: true, disableStream: true, standardFontDataUrl: "/pdf/standard_fonts/", wasmUrl: "/pdf/wasm/", isEvalSupported: false } as Parameters<typeof lib.getDocument>[0]);
    task = t; return Promise.race([t.promise, broken]);
  })();
  book.doc.catch(() => { books.delete(file); down.set(file, Date.now()); });
  books.set(file, book);
  for (const [k, b] of books) { if (books.size <= 2) break; books.delete(k); b.close(); }
  return book;
}

/** The credit that NCERT's licence asks for. */
export const creditHtml = (file: string): string => `Pages © NCERT, unchanged from <a href="https://diksha.gov.in/" target="_blank" rel="noopener">DIKSHA</a>, licence <a href="https://creativecommons.org/licenses/${file === "leph204" ? "by-nd" : "by-nc-nd"}/4.0/" target="_blank" rel="noopener">CC ${file === "leph204" ? "BY-ND" : "BY-NC-ND"} 4.0</a>. The highlights are ours; NCERT has not approved this site.`;
/** An empty page; drawPage fills it. */
export const pageHtml = (label: string): string => (meta.viewer === "image" ? `<img alt="${label}">` : `<canvas role="img" aria-label="${label}"></canvas>`);
const drawing = new WeakMap<HTMLCanvasElement, RenderTask>();

/** Draws a page into its frame. Returns false when the book has changed since the highlights were made. */
export async function drawPage(frame: HTMLElement, file: string, page: number): Promise<boolean> {
  const img = maybe<HTMLImageElement>("img", frame);
  if (img) {
    const src = `/ncert/${file}/${page}.webp`;
    try { await new Promise<void>((yes, no) => { img.onload = () => yes(); img.onerror = () => no(new Error("no picture")); img.src = src; }); }
    catch (e) { if ((await fetch(src).catch(() => null))?.status === 404) throw new Error("Invalid page"); throw e; } // the end of the chapter, or a passing fault
    return true;
  }
  const canvas = frame.querySelector("canvas"); if (!canvas) return true;
  const slow = setTimeout(() => { frame.dataset.note = "NCERT’s website is slow to answer. Still trying…"; }, 4000);
  let book: Book, p: Awaited<ReturnType<PDFDocumentProxy["getPage"]>>;
  try { book = open(file); p = await (await book.doc).getPage(page + 1); } finally { clearTimeout(slow); delete frame.dataset.note; }
  if (!canvas.isConnected) return true;
  const base = p.getViewport({ scale: 1 }), view = p.getViewport({ scale: frame.clientWidth * Math.min(2, Math.max(1.5, devicePixelRatio)) / base.width });
  drawing.get(canvas)?.cancel(); canvas.width = Math.round(view.width); canvas.height = Math.round(view.height);
  const task = p.render({ canvas, viewport: view }); drawing.set(canvas, task); await task.promise;
  return book.same;
}
/** Gives back the memory of a page that has scrolled far away. */
export function clearPage(frame: HTMLElement): void {
  const c = frame.querySelector("canvas"); if (!c?.width) return; drawing.get(c)?.cancel(); c.width = c.height = 0; frame.classList.remove("ready");
}
export const officialPdf = (file: string, page: number): string => `https://ncert.nic.in/textbook/pdf/${file}.pdf#page=${page + 1}`;
export const failedHtml = (file: string, page: number): string => meta.viewer === "image" ? '<div class="page-fail"><p>This page did not load. Check your connection.</p><button type="button" class="btn small" data-again>Try again</button></div>' : `<div class="page-fail"><p>NCERT’s website is not answering, so this page cannot be shown right now.</p><button type="button" class="btn small" data-again>Try again</button> <a class="linkish" target="_blank" rel="noopener" href="${officialPdf(file, page)}">Open on ncert.nic.in</a></div>`;
