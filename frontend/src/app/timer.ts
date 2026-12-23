/** Three-hour practice timer. It lives for this visit only. */
import { maybe } from "../lib/dom";
import { toast } from "./core";

export const NEET_SECS = 3 * 3600;
let left = NEET_SECS, ends = 0, id: number | undefined;
const two = (x: number): string => String(x).padStart(2, "0");
const text = (s: number): string => `${Math.floor(s / 3600)}:${two(Math.floor((s % 3600) / 60))}:${two(s % 60)}`;
const label = (): string => (id ? "Pause" : left === 0 ? "Start again" : left < NEET_SECS ? "Resume" : "Start");

export const timerHtml = (): string => `<div class="timer-box" role="group" aria-label="Practice timer"><svg class="t-ring" viewBox="0 0 44 44" aria-hidden="true"><circle cx="22" cy="22" r="19"/><circle class="t-arc" cx="22" cy="22" r="19" pathLength="1"/></svg>
  <span class="t-val"></span><div class="timer-btns"><button type="button" data-timer="toggle"></button><button type="button" data-timer="reset">Reset</button></div></div>`;
export function paintTimer(): void {
  const box = maybe(".timer-box"); if (!box) return;
  box.classList.toggle("low", left > 0 && left <= 900); box.classList.toggle("running", !!id); box.style.setProperty("--left", String(left / NEET_SECS));
  const val = maybe(".t-val", box), btn = maybe("[data-timer=toggle]", box); if (val) val.textContent = text(left); if (btn && btn.textContent !== label()) btn.textContent = label();
}
export function stopTimer(): void { clearInterval(id); id = undefined; }
export function resetTimer(): void { stopTimer(); left = NEET_SECS; paintTimer(); }
export function toggleTimer(): void {
  if (id) { stopTimer(); toast("Timer paused"); }
  else {
    if (!left) left = NEET_SECS;
    ends = Date.now() + left * 1000; // counted from the clock, so a sleeping tab does not lose time
    id = window.setInterval(() => { left = Math.max(0, Math.round((ends - Date.now()) / 1000)); if (!left) { stopTimer(); toast("Time is up. Three hours are over."); } paintTimer(); }, 500);
    toast("Three-hour timer started");
  }
  paintTimer();
}
