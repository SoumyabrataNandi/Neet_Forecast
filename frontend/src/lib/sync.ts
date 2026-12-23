/** Keeps answers, flags and the revision list in the signed-in account. The browser copy stays the working copy. */
import { readJson, writeJson } from "./dom";
import type { Me } from "./types";

const KEY = /^neet:(rev|(flags:)?\d{4}:\d)$/, DIRTY = "neet:dirty", OWNER = "neet:owner";
export const account: Me = { accounts: false, user: null };

const mine = (): string[] => Object.keys(localStorage).filter(k => KEY.test(k));
const dirty = (): Set<string> => new Set(readJson<string[]>(DIRTY, []));
const setDirty = (s: Set<string>): void => { if (s.size) writeJson(DIRTY, [...s]); else localStorage.removeItem(DIRTY); };
export function wipe(): void { for (const k of [...mine(), DIRTY, OWNER]) localStorage.removeItem(k); }

let timer: number | undefined, sending: Promise<void> | null = null, hiddenAt = 0, onRefresh: () => void = () => { /* set by the app */ };
export const whenRefreshed = (f: () => void): void => { onRefresh = f; };

async function send(keepalive: boolean): Promise<void> {
  for (const key of dirty()) {
    const raw = localStorage.getItem(key);
    const r = await fetch("/api/progress", { method: "PUT", keepalive, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key, value: raw ? (JSON.parse(raw) as unknown) : {} }) });
    if (!r.ok && r.status !== 422) throw new Error(String(r.status));
    if (localStorage.getItem(key) === raw) { const d = dirty(); d.delete(key); setDirty(d); } // changed again while sending: keep it for the next round
  }
}
export function flush(keepalive = false): Promise<void> {
  clearTimeout(timer);
  if (!account.user) return Promise.resolve();
  return (sending ??= send(keepalive).finally(() => { sending = null; }));
}
/** Call after every local save. */
export function changed(key: string): void {
  if (!account.user) return;
  setDirty(dirty().add(key)); clearTimeout(timer);
  timer = window.setTimeout(() => { flush().then(() => { const [next] = dirty(); if (next) changed(next); }, () => { /* offline: tried again on the next change */ }); }, 900);
}

const sorted = (v: unknown): unknown => (Array.isArray(v) || !v || typeof v !== "object" ? v : Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)).map(([k, x]) => [k, sorted(x)])));
const same = (a: unknown, b: unknown): boolean => JSON.stringify(sorted(a)) === JSON.stringify(sorted(b));

/** Brings the account's copy here. True when something on this device changed. */
async function pull(): Promise<boolean> {
  const r = await fetch("/api/progress"); if (!r.ok) throw new Error(String(r.status));
  const { items } = (await r.json()) as { items: Record<string, unknown> }, d = dirty(), adopt = !localStorage.getItem(OWNER);
  let diff = false;
  for (const k of mine()) if (!(k in items) && !d.has(k)) { if (adopt) d.add(k); else { localStorage.removeItem(k); diff = true; } }
  for (const [k, v] of Object.entries(items)) if (!d.has(k) && !same(readJson<unknown>(k, null), v)) { writeJson(k, v); diff = true; }
  setDirty(d); if (account.user) localStorage.setItem(OWNER, account.user.id);
  if (d.size) flush().catch(() => { /* tried again later */ });
  return diff;
}
export async function start(): Promise<Me> {
  const r = await fetch("/api/auth/me"); if (!r.ok) throw new Error(String(r.status));
  Object.assign(account, (await r.json()) as Me);
  if (!account.user) return account;
  const owner = localStorage.getItem(OWNER); if (owner && owner !== account.user.id) wipe(); // someone else used this browser
  try { await flush(); await pull(); } catch { /* offline: carry on with the copy on this device */ }
  return account;
}
addEventListener("online", () => { if (dirty().size) flush().catch(() => { /* still offline */ }); });
document.addEventListener("visibilitychange", () => {
  if (!account.user) return;
  if (document.hidden) { hiddenAt = Date.now(); if (dirty().size) flush(true).catch(() => { /* tried again later */ }); return; }
  if (Date.now() - hiddenAt > 20000) flush().then(pull).then(diff => { if (diff) onRefresh(); }, () => { /* offline */ }); // answers may have been added on another device
});
