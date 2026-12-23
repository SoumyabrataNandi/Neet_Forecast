/** The password rules, shown while typing. neet/auth.py applies the same ones and has the last word. */
import weak from "../../../neet/weak.json";
import { calm } from "./motion";

const plain = (s: string): string => [...s].map(c => (weak.swaps as Record<string, string>)[c] ?? c).join("");
/** What remains once common words, names, years, runs and repeats are taken out. */
function left(s: string, words: string[]): string {
  for (const w of [...new Set(words)].filter(w => w.length > 2).sort((a, b) => b.length - a.length)) s = s.replaceAll(w, " ");
  s = s.replace(/(?:19|20)\d\d/g, " ").replace(/(.)\1{2,}/g, " ");
  let out = "";
  for (let i = 0; i < s.length;) {
    let n = s.length - i; while (n > 2 && !weak.runs.some(r => r.includes(s.slice(i, i + n)))) n--;
    if (n > 2) { i += n; out += " "; } else out += s[i++];
  }
  return out.replace(/[^\p{L}\p{N}]/gu, "");
}
export interface Rule { ok: boolean; text: string }
export function rules(pw: string, name = "", email = ""): Rule[] {
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter(k => k.test(pw)).length, low = pw.toLowerCase();
  const mine = `${name} ${email.split("@")[0]}`.toLowerCase().split(/[^\p{L}]+/u).filter(Boolean), words = [...weak.words, ...mine];
  const rest = [left(low, words), left(plain(left(low, [])), words), left(plain(low), words)].sort((a, b) => a.length - b.length)[0]!;
  return [
    { ok: pw.length >= 10, text: "10 characters or more" },
    { ok: pw.length >= 16 || (pw.length > 0 && kinds >= 3), text: "Capital letters, numbers and symbols mixed in, or a phrase of 16 characters" },
    { ok: rest.length >= 7 && new Set(rest).size >= 5, text: "No names, common words or runs such as 123" },
  ];
}
export const problem = (pw: string, name = "", email = ""): string => (rules(pw, name, email).every(r => r.ok) ? "" : "This password does not meet every rule below yet.");

/** Draws the rules under a password box and fills a bubble as each one is met. */
export function watch(input: HTMLInputElement, list: HTMLElement, who: () => [string, string], others: (HTMLInputElement | null)[] = []): void {
  list.innerHTML = rules("").map(r => `<li><i aria-hidden="true"></i><span>${r.text}</span><b class="sr"></b></li>`).join("");
  const items = [...list.children] as HTMLElement[];
  const draw = (): void => rules(input.value, ...who()).forEach((r, i) => {
    const li = items[i]; if (!li) return; const had = li.classList.contains("ok"); li.classList.toggle("ok", r.ok); li.querySelector("b")!.textContent = r.ok ? ", met" : ", not met yet";
    if (r.ok && !had && !calm()) li.querySelector("i")!.animate([{ transform: "scale(.6)" }, { transform: "scale(1.2)" }, { transform: "none" }], 260);
  });
  [input, ...others].forEach(i => i?.addEventListener("input", draw)); draw();
}
