/** Sign-in, sign-up and account forms. */
import "./site";
import { Field } from "./field/field";
import { $, all, hit, maybe } from "./lib/dom";
import { calm } from "./lib/motion";
import { problem, watch } from "./lib/password";
import { account, flush, start, wipe } from "./lib/sync";
import type { Me } from "./lib/types";

const byId = (id: string): HTMLElement | null => document.getElementById(id);
/** Only ever a page of this site. */
function next(): string {
  try { const u = new URL(new URLSearchParams(location.search).get("next") ?? "/app", location.origin); return u.origin === location.origin && /^\/(app|account|admin)$/.test(u.pathname) ? u.pathname + u.hash : "/app"; } catch { return "/app"; }
}
class Refused extends Error { constructor(message: string, readonly status = 0, readonly field = "") { super(message); } }
interface Sent { verify?: string; email?: string }
async function post(path: string, body: Record<string, unknown> = {}): Promise<Sent> {
  let r: Response;
  try { r = await fetch(`/api/auth/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Refused("Could not reach the server. Check your connection and try again."); }
  if (r.ok) return (await r.json().catch(() => ({}))) as Sent;
  const d = ((await r.json().catch(() => ({}))) as { detail?: { message?: string; field?: string } }).detail;
  throw new Refused(d?.message ?? "Something went wrong. Try again.", r.status, d?.field);
}
function say(name: string, text = ""): void {
  const m = byId(`${name}-err`), i = byId(name); if (m) m.textContent = text;
  if (text) i?.setAttribute("aria-invalid", "true"); else i?.removeAttribute("aria-invalid");
}

document.addEventListener("click", e => {
  const b = hit(e, "[data-show]"), i = b && byId(b.dataset.show ?? ""); if (!b || !(i instanceof HTMLInputElement)) return;
  const on = i.type === "password"; i.type = on ? "text" : "password"; b.textContent = on ? "Hide" : "Show"; b.setAttribute("aria-pressed", String(on));
});

const value = (id: string): string => { const i = byId(id); return i instanceof HTMLInputElement ? i.value : ""; };
/** Whose password it is, so that it cannot be their own name. */
const who = (): [string, string] => [account.user?.name ?? value("name"), account.user?.email ?? (value("email") || waiting()?.email || "")];
/** The sign-up or reset that is waiting for its code. Kept for this tab only. */
interface Waiting { ticket: string; email: string }
function waiting(): Waiting | null { try { return JSON.parse(sessionStorage.getItem("neet:code") ?? "null") as Waiting | null; } catch { return null; } }
function wait(s: Sent): void { sessionStorage.setItem("neet:code", JSON.stringify({ ticket: s.verify, email: s.email })); }
const CHECK: Record<string, (i: HTMLInputElement, form: HTMLFormElement) => string> = {
  name: i => (i.value.trim() ? "" : "Enter your name."),
  email: i => (/^\S+@\S+\.\S+$/.test(i.value.trim()) ? "" : "Enter a full email address, such as name@example.com."),
  password: (i, f) => (!i.value ? "Enter your password." : f.id === "signup" ? problem(i.value, ...who()) : ""),
  new: i => (!i.value ? "Enter a new password." : problem(i.value, ...who())),
  code: i => (/^\d{6}$/.test(i.value.replace(/\s/g, "")) ? "" : "Enter the six digits from the email."),
  dpassword: i => (i.value ? "" : "Enter your password."),
  agree: i => (i.checked ? "" : "Accept the terms to create an account."),
};
type Values = Record<string, string | boolean>;
function wire(id: string, work: (v: Values) => Promise<void>, rename: Record<string, string> = {}): void {
  const form = maybe<HTMLFormElement>(`#${id}`); if (!form) return;
  const inputs = [...form.elements].filter((i): i is HTMLInputElement => i instanceof HTMLInputElement && i.name in CHECK), btn = $<HTMLButtonElement>("[type=submit]", form), label = btn.textContent;
  const check = (i: HTMLInputElement): string => CHECK[i.name]?.(i, form) ?? "";
  const nudge = (i: Element | null): void => { if (i && !calm()) i.animate([{ transform: "none" }, { transform: "translateX(-6px)" }, { transform: "translateX(4px)" }, { transform: "none" }], 240); };
  inputs.forEach(i => { i.addEventListener("blur", () => { if (i.value && i.type !== "checkbox") say(i.name, check(i)); }); i.addEventListener("input", () => say(i.name)); });
  form.addEventListener("submit", async e => {
    e.preventDefault(); const top = maybe(".form-msg", form); if (top) top.textContent = "";
    const bad = inputs.filter(i => { const m = check(i); say(i.name, m); return m; }); if (bad[0]) { bad[0].focus(); nudge(bad[0].closest(".f")); return; }
    btn.disabled = true; btn.classList.add("busy"); btn.textContent = "One moment…";
    try { await work(Object.fromEntries(inputs.map(i => [i.name, i.type === "checkbox" ? i.checked : i.value]))); }
    catch (x) {
      const { status, field, message } = x instanceof Refused ? x : new Refused("Something went wrong. Try again.");
      if (status === 401 && location.pathname === "/account") { location.replace("/signin?next=%2Faccount"); return; }
      const name = rename[field] ?? field, i = name ? byId(name) : null;
      if (i && form.contains(i)) { say(name, message); i.focus(); nudge(i.closest(".f")); } else if (maybe(".form-msg", form)) $(".form-msg", form).textContent = message; else say(inputs[0]?.name ?? "form", message);
    }
    btn.disabled = false; btn.classList.remove("busy"); btn.textContent = label;
  });
}
const leave = async (to: string): Promise<void> => { location.replace(to); await new Promise(() => { /* the page is leaving */ }); };
const enter = (path: string) => async (v: Values): Promise<void> => { const s = await post(path, v); if (s.verify) { wait(s); await leave("/verify" + location.search); } await leave(next()); };
wire("signin", enter("signin")); wire("signup", enter("signup"));
all<HTMLAnchorElement>("[data-keep]").forEach(a => { a.search = location.search; });

for (const id of ["password", "new"]) { const i = byId(id), list = byId(`${id}-rules`); if (i instanceof HTMLInputElement && list) watch(i, list, who, [maybe("#name"), maybe("#email")]); }

/* ---------- codes sent by email ---------- */
const showEmail = (): void => { const w = waiting(); if (w) all("[data-email]").forEach(x => { x.textContent = w.email; }); };
const again = maybe<HTMLButtonElement>("#resend");
function rest(seconds: number): void { // a short wait, so that the first email has time to arrive
  if (!again) return; const note = $("#resend-note"), end = Date.now() + seconds * 1000; again.disabled = true;
  note.textContent = `in ${seconds} s`;
  const t = setInterval(() => { const left = Math.ceil((end - Date.now()) / 1000); if (left > 0) note.textContent = `in ${left} s`; else { clearInterval(t); note.textContent = ""; again.disabled = false; } }, 250);
}
again?.addEventListener("click", async () => {
  again.disabled = true; say("code");
  try { await post("resend", { ticket: waiting()?.ticket ?? "" }); rest(60); } catch (x) { say("code", x instanceof Error ? x.message : "Something went wrong. Try again."); again.disabled = false; }
});
if (byId("verify")) { if (!waiting()) location.replace("/signin"); showEmail(); rest(30); byId("code")?.focus(); }
wire("verify", async v => { await post("verify", { ticket: waiting()?.ticket ?? "", code: v.code }); sessionStorage.removeItem("neet:code"); await leave(next()); });
wire("forgot", async v => { wait(await post("forgot", v)); showEmail(); $("#step-1").hidden = true; $("#step-2").hidden = false; rest(30); byId("code")?.focus(); });
wire("reset", async v => { await post("reset", { ticket: waiting()?.ticket ?? "", code: v.code, new: v.new }); sessionStorage.removeItem("neet:code"); await leave(next()); });
const code = byId("code");
if (code instanceof HTMLInputElement) code.addEventListener("input", () => { code.value = code.value.replace(/\D/g, "").slice(0, 6); if (code.value.length === 6 && code.form?.id === "verify") code.form.requestSubmit(); });

if (document.body.classList.contains("auth-body")) {
  fetch("/api/auth/me").then(r => r.json() as Promise<Me>).then(m => { if (m.user || !m.accounts) location.replace(next()); const f = maybe("#forgot-link"); if (f) f.hidden = !m.mail; }).catch(() => { /* stay on the form */ });
  const sky = maybe<HTMLCanvasElement>("#sky"); if (sky?.offsetParent) new Field(sky, "helix", { count: 380, shade: true, enter: true });
}

const out = maybe<HTMLButtonElement>("#signout");
if (out) {
  const main = $("#main");
  const toast = (t: string): void => { const x = $("#toast"); x.textContent = t; x.classList.add("on"); setTimeout(() => x.classList.remove("on"), 3500); };
  start().then(() => {
    if (!account.accounts) { location.replace("/app"); return; } if (!account.user) { location.replace("/signin?next=%2Faccount"); return; }
    const { name, email } = account.user; $("#av").textContent = ([...name][0] ?? "").toUpperCase(); $("#who-name").textContent = name; $("#who-email").textContent = email; main.hidden = false; $("#to-admin").hidden = !account.user.admin;
  }).catch(() => { main.hidden = false; main.innerHTML = "<h1>Your account</h1><p>It could not be loaded. Check your connection and reload the page.</p>"; });
  out.addEventListener("click", async () => {
    out.disabled = true;
    try { await flush(); } catch { if (!confirm("Your latest answers could not be saved. Sign out anyway?")) { out.disabled = false; return; } }
    try { await post("signout"); } catch (x) { out.disabled = false; toast(x instanceof Error ? x.message : "Something went wrong. Try again."); return; }
    wipe(); location.replace("/");
  });
  wire("change", async v => { await post("password", { password: v.password, new: v.new }); $<HTMLFormElement>("#change").reset(); toast("Password changed. Other devices are signed out."); });
  wire("delete", async v => {
    if (!confirm("Delete your account and all your progress? This cannot be undone.")) return;
    await post("delete", { password: v.dpassword }); wipe(); location.replace("/");
  }, { password: "dpassword" });
}
