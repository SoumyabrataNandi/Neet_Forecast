/** State, data access and formatting shared by the five sections of the tool. */
import katex from "katex";
import { $, esc, readJson, writeJson } from "../lib/dom";
import { account, changed } from "../lib/sync";
import type { Meta, Picks, RevisionList, Subject, SubjectFilter } from "../lib/types";

export const SUBJECTS: readonly Subject[] = ["Physics", "Chemistry", "Biology"];
export const FILTERS: readonly SubjectFilter[] = ["All", ...SUBJECTS];
export const color = (s: Subject): string => `var(--${s.toLowerCase()})`;
export const TABS = ["paper", "weightage", "ncert", "revise", "accuracy"] as const;
export type Tab = (typeof TABS)[number];
export type Status = "all" | "unanswered" | "flagged" | "wrong";
export type Sort = "weight" | "alpha" | "k11" | "k12";
/** Puts a loaded section on the page. */
export type Draw = () => void;

export const st = {
  tab: "paper" as Tab, year: 2027, variant: 0, subject: "All" as SubjectFilter, find: "", status: "all" as Status,
  wsort: "weight" as Sort, wfind: "", wsubj: "All" as SubjectFilter, nfind: "", rmode: "top" as "top" | "all" | "due", rfind: "",
  /** open textbook chapter and page */ ch: null as string | null, pg: null as number | null,
  show: false, revealed: new Set<number>(),
};
export let meta: Meta;
export const setMeta = (m: Meta): void => { meta = m; };
export const view = $("#view");

export const askSignIn = (): void => location.replace("/signin?next=" + encodeURIComponent("/app" + (location.hash || "#paper")));
export const guest = (): boolean => account.accounts && !account.user;

/** The site was updated while this tab was open, so its scripts no longer match the server. */
export let outdated = false;
let build = "";
const cache = new Map<string, Promise<unknown>>();
/** Each answer from the server is fetched once per visit; failures are tried again. */
export function get<T>(url: string): Promise<T> {
  let p = cache.get(url);
  if (!p) {
    p = fetch(url).then(r => { const b = r.headers.get("X-Build") ?? ""; if (b && build && b !== build) outdated = true; build ||= b; if (r.status === 401) askSignIn(); if (!r.ok) throw new Error(String(r.status)); return r.json() as Promise<unknown>; });
    p.catch(() => cache.delete(url)); cache.set(url, p);
  }
  return p as Promise<T>;
}

export const go = (tab: Tab, year: number, variant = 0, ch?: string | null, extra = ""): void => {
  const h = `#${tab}?year=${year}${variant ? `&set=${variant + 1}` : ""}${ch ? `&ch=${ch}` : ""}${extra}`;
  if (location.hash === h) dispatchEvent(new HashChangeEvent("hashchange")); else location.hash = h;
};

/* ---------- icons ---------- */
const icon = (d: string, box = 20, cls = ""): string => `<svg ${cls ? `class="${cls}" ` : ""}viewBox="0 0 ${box} ${box}" aria-hidden="true">${d}</svg>`;
export const ICO = {
  search: icon('<circle cx="9" cy="9" r="5.5"/><path d="m13.2 13.2 3.3 3.3"/>', 20, "s-ico"),
  eye: icon('<path d="M2.5 10s2.8-5 7.5-5 7.5 5 7.5 5-2.8 5-7.5 5-7.5-5-7.5-5Z"/><circle cx="10" cy="10" r="2.2"/>'),
  eyeOff: icon('<path d="M3 3l14 14M8.5 8.5a2.2 2.2 0 0 0 3 3M5.3 5.7C3.6 7.1 2.5 10 2.5 10s2.8 5 7.5 5c1.5 0 2.8-.4 4-.9M17.5 10s-1.2-2.2-3.4-3.6"/>'),
  flag: icon('<path d="M4.5 17V3.5h9l-1.8 3.5L13.5 10.5h-9"/>'),
  print: icon('<path d="M5.5 7V3.5h9V7M5.5 14H4a1.5 1.5 0 0 1-1.5-1.5v-4A1.5 1.5 0 0 1 4 7h12a1.5 1.5 0 0 1 1.5 1.5v4A1.5 1.5 0 0 1 16 14h-1.5"/><rect x="5.5" y="11.5" width="9" height="5" rx=".8"/>'),
  prev: icon('<path d="m10 3.5-4.5 4.5 4.5 4.5"/>', 16), next: icon('<path d="m6 3.5 4.5 4.5-4.5 4.5"/>', 16),
};

/* ---------- small feedback ---------- */
let toastTimer: number | undefined;
export function toast(message: string): void {
  const el = $("#toast"); el.textContent = message; el.classList.add("on");
  clearTimeout(toastTimer); toastTimer = window.setTimeout(() => el.classList.remove("on"), 2400);
}
export function updateRevBadge(): void {
  const badge = $("#rev-badge"), due = Object.values(readJson<RevisionList>("neet:rev", {})).filter(o => o.due <= Date.now()).length;
  const text = due > 99 ? "99+" : String(due); if (!badge.hidden && badge.textContent !== text) badge.animate([{ scale: 1 }, { scale: 1.35 }, { scale: 1 }], 260);
  badge.hidden = !due; badge.textContent = text;
}

/* ---------- question text ---------- */
const plain = (t: string): string => esc(t) // restore exponents flattened by text extraction: "10-7", "m s-1", "[M2] [L-2]"
  .replace(/\b10\s?[-−–](\d{1,2})\b(?!\s?(?:years|days|cm|mm|m\b))/g, "10<sup>−$1</sup>")
  .replace(/\b(ms|m|cm|s|kg|mol|K|J|N|Hz|rad|min)[-−–]([1-4])\b/g, "$1<sup>−$2</sup>")
  .replace(/\[([MLTAKFQ])([-−–]?)(\d)\]/g, (_, u: string, m: string, d: string) => `[${u}<sup>${m ? "−" : ""}${d}</sup>]`);
/** Escapes everything, then typesets \( ... \). */
export const math = (t: unknown): string => String(t).split(/(\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\])/).map(p => {
  if (!/^\\[([]/.test(p)) return plain(p);
  try { return katex.renderToString(p.slice(2, -2), { throwOnError: true, strict: false }); }
  catch { return esc(p.slice(2, -2).replace(/\\(?:mathrm|text|left|right)\b/g, "").replace(/[{}\\$]/g, "")); }
}).join("");
/** Gives statements, assertions and match-lists their own lines. */
export function stem(t: string): string {
  const m: string[] = [], safe = t.replace(/\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]/g, x => `\u0001${m.push(x) - 1}\u0002`);
  let s = safe.replace(/\s+(?=(?:Statement[\s-]*(?:I{1,3}|[12])\s*[:.]|Assertion\s*(?:\(?A\)?)?\s*:|Reason\s*(?:\(?R\)?)?\s*:|In the light of|Choose the (?:correct|most)|Select the correct|List[\s-]*I\b(?!\s*with)))/g, "\n");
  if ((s.match(/(?:^|\s)\(?[a-eA-E][.)]\s/g) ?? []).length >= 3) s = s.replace(/\s+(?=\(?[a-eA-E][.)]\s)/g, "\n");
  return s.split("\n").map((x, i) => { const h = math(x.replace(/\u0001(\d+)\u0002/g, (_, k: string) => m[Number(k)] ?? "")); return i ? `<span class="ln">${h}</span>` : h; }).join("");
}

/* ---------- saved answers ---------- */
const key = (): string => `neet:${st.year}:${st.variant}`, flagKey = (): string => `neet:flags:${st.year}:${st.variant}`;
export const picks = (): Picks => readJson<Picks>(key(), {});
export const savePicks = (p: Picks): void => { writeJson(key(), p); changed(key()); };
export const flags = (): Set<number> => new Set(readJson<number[]>(flagKey(), []));
export const saveFlags = (f: Set<number>): void => { writeJson(flagKey(), [...f]); changed(flagKey()); };
export const band = (p: number): string => (p >= 0.7 ? "High chance" : p >= 0.3 ? "Medium chance" : "Long shot");
export const bandCls = (p: number): string => (p >= 0.7 ? "high" : p >= 0.3 ? "med" : "");

/* ---------- shared controls ---------- */
export const seg = <T extends string>(label: string, attr: string, items: readonly (readonly [T, string])[], current?: T): string =>
  `<div class="seg" role="group" aria-label="${label}">${items.map(([k, t]) => `<button type="button" data-${attr}="${k}" aria-pressed="${k === current}">${t}</button>`).join("")}</div>`;
export const searchBox = (id: string, label: string, placeholder: string, value: string): string =>
  `<div class="grow search-wrap">${ICO.search}<input type="search" id="${id}" aria-label="${label}" placeholder="${placeholder}" value="${esc(value)}"><button type="button" class="search-clear" id="${id}-clear" aria-label="Clear search" ${value ? "" : "hidden"}>×</button></div>`;
/** Wires a search box: waits for a pause in typing, and clears on ×. */
export function onSearch(id: string, wait: number, apply: (text: string) => void): (text: string) => void {
  const input = $<HTMLInputElement>(`#${id}`), clear = $(`#${id}-clear`); let timer: number | undefined;
  const set = (text: string): void => { input.value = text; clear.hidden = !text; clearTimeout(timer); };
  input.addEventListener("input", () => { clear.hidden = !input.value; clearTimeout(timer); timer = window.setTimeout(() => apply(input.value), wait); });
  clear.addEventListener("click", () => { set(""); apply(""); input.focus(); });
  return set;
}
export const press = (root: ParentNode, attr: string, value: string): void => root.querySelectorAll(`[data-${attr}]`).forEach(b => b.setAttribute("aria-pressed", String(b.getAttribute(`data-${attr}`) === value)));
