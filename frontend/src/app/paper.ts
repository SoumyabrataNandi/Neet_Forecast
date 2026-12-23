import { $, all, esc, hit, maybe, pct } from "../lib/dom";
import { calm, count, OUT, reveal } from "../lib/motion";
import { account } from "../lib/sync";
import type { Answers, Paper, Picks, Question, Subject } from "../lib/types";
import { band, bandCls, color, FILTERS, flags, get, go, ICO, math, onSearch, picks, press, saveFlags, savePicks, searchBox, seg, st, stem, SUBJECTS, toast, updateRevBadge, view, type Draw, type Status } from "./core";
import { missed } from "./revise";
import { sourceLine } from "./source";
import { paintTimer, resetTimer, timerHtml, toggleTimer } from "./timer";

let gridOpen = innerWidth > 960;

export async function paper(): Promise<Draw> {
  const base = `/api/paper/${st.year}`, q = `?variant=${st.variant}`, d = await get<Paper>(base + q);
  let ans: Answers | null = st.show || st.revealed.size ? await get<Answers>(`${base}/answers${q}`) : null;
  const need = async (): Promise<Answers> => (ans ??= await get<Answers>(`${base}/answers${q}`));
  /** The answer, once the person has asked to see it. */
  const known = (n: number) => (ans && (st.show || st.revealed.has(n)) ? ans[n] ?? null : null);

  const card = (x: Question, p: Picks, fl: Set<number>): string => {
    const a = known(x.n), my = p[x.n], flagged = fl.has(x.n);
    return `<article class="q${flagged ? " is-flagged" : ""}" id="q${x.n}" data-n="${x.n}" data-subj="${x.subject}"><div class="n">${x.n}</div><div class="q-body">
      <div class="meta"><span class="topic-crumb">${esc(x.chapter)}: ${esc(x.topic)}</span>
        <span class="pill ${bandCls(x.likelihood)}" tabindex="0" data-tip="Estimated chance that this topic takes this slot: ${pct(x.likelihood)}">${band(x.likelihood)}</span>
        <span class="pill">${x.source === "new" ? "New question" : `Asked in ${x.years.join(", ")}`}</span>
        ${flagged ? '<span class="pill warn">Flagged</span>' : ""}
        ${x.verified ? "" : '<span class="pill warn" tabindex="0" data-tip="Only one source for this answer, so confirm it with your textbook.">Answer not cross-checked</span>'}</div>
      <div class="stem">${stem(x.q)}</div>
      <fieldset class="opts" aria-label="Options for question ${x.n}">${x.options.map((o, i) => {
        const c = a ? (i === a.answer ? "right" : my === i ? "wrong" : "") : "";
        return `<label class="opt ${c}"><input type="radio" name="q${x.n}" value="${i}" data-l="${i + 1}" ${my === i ? "checked" : ""}><span>${math(o)}</span>${c ? `<em>${c === "right" ? "Correct" : "Your answer"}</em>` : ""}</label>`;
      }).join("")}</fieldset>
      ${a ? `<div class="sol"><b>Answer: (${a.answer + 1})</b>${a.explanation ? " " + math(a.explanation) : ""}</div>${sourceLine(x.ref)}` : ""}
      <div class="q-actions">${a ? "" : `<button type="button" class="btn small" data-reveal="${x.n}">${ICO.eye} Show answer</button>`}
        <button type="button" class="btn small${flagged ? " flagged" : ""}" data-flag="${x.n}" aria-pressed="${flagged}">${ICO.flag} ${flagged ? "Flagged" : "Flag"}</button></div>
      ${a ? "" : sourceLine(x.ref, true)}</div></article>`;
  };

  const visible = (p: Picks, fl: Set<number>): Question[] => {
    const f = st.find.trim().toLowerCase();
    return d.questions.filter(x => {
      if (st.subject !== "All" && x.subject !== st.subject) return false;
      if (f && !`${x.chapter} ${x.topic} ${x.q}`.toLowerCase().includes(f)) return false;
      if (st.status === "unanswered") return !(x.n in p);
      if (st.status === "flagged") return fl.has(x.n);
      if (st.status === "wrong") { const a = known(x.n); return !!a && x.n in p && p[x.n] !== a.answer; }
      return true;
    });
  };

  const chips = (p: Picks, fl: Set<number>): void => {
    const items: [Status, string][] = [["all", `All (${d.questions.length})`], ["unanswered", `Unanswered (${d.questions.length - Object.keys(p).length})`], ["flagged", `Flagged (${fl.size})`]];
    if (ans && (st.show || st.revealed.size)) items.push(["wrong", `Wrong (${d.questions.filter(x => { const a = known(x.n); return a && x.n in p && p[x.n] !== a.answer; }).length})`]);
    else if (st.status === "wrong") st.status = "all";
    $("#status-chips").innerHTML = items.map(([k, t]) => `<button type="button" class="chip" data-status="${k}" aria-pressed="${st.status === k}">${t}</button>`).join("");
  };

  let marksShown: number | null = null;
  /** The answer sheet is built once and then only updated, so its bubbles can shade in. */
  const buildSheet = (): void => {
    $(".omr").innerHTML = `<div class="omr-head"><h2>Answer sheet</h2><span class="omr-set">Set ${st.variant + 1} of 10</span></div>
      <p class="note">${account.user ? "Saved to your account." : "Saved privately in this browser."}</p>${timerHtml()}
      <div class="omr-progress" role="img"><i class="p-ans"></i><i class="p-ok"></i><i class="p-bad"></i></div>
      <div class="omr-stat-row"><span><strong></strong> of 180 answered</span><span class="pc"></span></div>
      <details class="grid" ${gridOpen ? "open" : ""}><summary>Question map</summary><div class="omr-legend"><span><i class="l-done"></i>Answered</span><span><i class="l-flag"></i>Flagged</span><span class="l-checked" hidden><i class="l-right"></i>Correct</span><span class="l-checked" hidden><i class="l-wrong"></i>Wrong</span></div>
        ${SUBJECTS.map(s => `<h3><span class="sh-l"><i class="sw" style="background:${color(s)}"></i>${s}</span><span class="sh-c" data-sc="${s}"></span></h3><div class="bubbles">${d.questions.filter(x => x.subject === s).map((x, i) => `<a href="#q${x.n}" data-j="${x.n}" style="--i:${i}">${x.n}</a>`).join("")}</div>`).join("")}</details>
      <div class="score"><div class="score-main" hidden><b></b><span class="acc-pill"></span></div><p></p><button type="button" class="linkish" id="clear">Clear my answers and flags</button></div>`;
    $<HTMLDetailsElement>(".grid").ontoggle = e => { gridOpen = (e.target as HTMLDetailsElement).open; };
    paintTimer();
  };
  const sheet = (p: Picks, fl: Set<number>): void => {
    const o = $(".omr"), vis = new Set(visible(p, fl).map(x => x.n)), n = Object.keys(p).length; let right = 0, wrong = 0;
    for (const x of d.questions) {
      const a = known(x.n), done = x.n in p; let cls = done ? "done" : "", say = done ? ", answered" : "";
      if (done && a) { const ok = p[x.n] === a.answer; if (ok) right++; else wrong++; cls = ok ? "right" : "wrong"; say = ok ? ", correct" : ", wrong"; }
      if (fl.has(x.n)) { cls += " flag"; say += ", flagged"; }
      const b = $(`[data-j="${x.n}"]`, o); b.className = `${cls}${vis.has(x.n) ? "" : " off"}`; b.setAttribute("aria-label", `Question ${x.n}${say}`);
    }
    for (const s of SUBJECTS) { const qs = d.questions.filter(x => x.subject === s); $(`[data-sc="${s}"]`, o).textContent = `${qs.filter(x => x.n in p).length}/${qs.length}`; }
    const checked = right + wrong, bar = (c: string, v: number): void => $(`.omr-progress .${c}`, o).style.setProperty("--w", String(v / 180));
    bar("p-ans", checked ? 0 : n); bar("p-ok", right); bar("p-bad", wrong); $(".omr-progress", o).setAttribute("aria-label", `${n} of 180 answered`);
    $(".omr-stat-row strong", o).textContent = String(n); $(".omr-stat-row .pc", o).textContent = `${Math.round(n / 1.8)}%`;
    all(".l-checked", o).forEach(e => { e.hidden = !checked; });
    const main = $(".score-main", o), marks = right * 4 - wrong; main.hidden = !checked;
    if (checked) { count($("b", main), marks, x => `${String(Math.round(x)).replace("-", "−")} marks`, marksShown ?? 0, 600); $(".acc-pill", main).textContent = `${Math.round(right / checked * 100)}% accurate`; }
    marksShown = checked ? marks : null;
    $(".score p", o).textContent = checked ? `${right} correct, ${wrong} wrong. +4 and −1, as in NEET.` : n ? `${n} answered. Show answers to see your marks.` : "Pick options to fill in your answer sheet.";
    $("#clear", o).hidden = !(n || fl.size);
  };

  const list = (): void => {
    const p = picks(), fl = flags(); chips(p, fl);
    const v = visible(p, fl); let last: Subject | "" = "";
    $(".count").textContent = v.length === d.questions.length ? "" : `Showing ${v.length} of ${d.questions.length} questions`;
    $("#list").innerHTML = v.length ? v.map(x => {
      let head = "";
      if (x.subject !== last) { last = x.subject; head = `<h2 class="subject-head"><i class="sw" style="background:${color(x.subject)}"></i>${x.subject}<span class="sh-cnt">${v.filter(z => z.subject === x.subject).length} questions</span></h2>`; }
      return head + card(x, p, fl);
    }).join("") : '<div class="empty"><p>No questions match these filters.</p><button type="button" class="btn" id="reset-filters">Reset filters</button></div>';
    sheet(p, fl);
  };
  const redraw = (n: number): void => {
    const x = d.questions[n - 1], el = maybe(`#q${n}`), p = picks(), fl = flags();
    if (el && x) { el.outerHTML = card(x, p, fl); $(`#q${n}`).classList.add("still"); }
    chips(p, fl); sheet(p, fl);
  };
  /** A wrong answer puts its topic on the revision list. */
  const note = (n: number): void => { const m = picks()[n], x = d.questions[n - 1], a = ans?.[n]; if (m !== undefined && x && a && m !== a.answer) { missed(x.topic_id, st.year, `${st.variant}.${n}`); updateRevBadge(); } };
  /** +4 or −1 lifts off the chosen option. */
  const flyMarks = (n: number): void => {
    const a = known(n), my = picks()[n], opt = maybe(`#q${n} .opt:has(input:checked)`); if (!a || my === undefined || !opt || calm()) return;
    const ok = my === a.answer, el = document.createElement("span"); el.className = `fly ${ok ? "good" : "bad"}`; el.textContent = ok ? "+4" : "−1"; el.setAttribute("aria-hidden", "true"); opt.append(el);
    el.animate([{ opacity: 0, transform: "translateY(8px) scale(.9)" }, { opacity: 1, transform: "translateY(-10px) scale(1)", offset: 0.25 }, { opacity: 1, transform: "translateY(-16px)", offset: 0.7 }, { opacity: 0, transform: "translateY(-34px)" }], { duration: 1100, easing: OUT }).finished.finally(() => el.remove());
    if (!ok) opt.animate([{ transform: "translateX(0)" }, { transform: "translateX(-5px)" }, { transform: "translateX(4px)" }, { transform: "translateX(-2px)" }, { transform: "translateX(0)" }], 260);
  };
  const unfold = (n: number): void => { if (!calm()) all(`#q${n} .sol, #q${n} .src`).forEach((e, i) => e.animate([{ opacity: 0, transform: "translateY(-6px)" }, { opacity: 1, transform: "none" }], { duration: 260, delay: i * 50, easing: OUT, fill: "backwards" })); };

  return () => {
    view.innerHTML = `<div class="paper"><aside class="omr" aria-label="Answer sheet"></aside><div class="paper-main"><div class="toolbar-card">
        <div class="tools">${seg("Subject", "s", FILTERS.map(s => [s, s] as const), st.subject)}${searchBox("find", "Search questions, chapters or topics", "Search a chapter, topic or keyword", st.find)}</div>
        <div class="tools"><button type="button" class="btn" id="toggle" aria-pressed="${st.show}">${st.show ? ICO.eyeOff + " Hide all answers" : ICO.eye + " Show all answers"}</button>
          <div class="set-stepper" role="group" aria-label="Practice set"><button type="button" data-set-step="-1" aria-label="Previous set">${ICO.prev}</button>
            <select id="set-pick" aria-label="Choose question set">${Array.from({ length: 10 }, (_, i) => `<option value="${i}" ${i === st.variant ? "selected" : ""}>Set ${i + 1} of 10</option>`).join("")}</select>
            <button type="button" data-set-step="1" aria-label="Next set">${ICO.next}</button></div>
          <button type="button" class="btn" id="print">${ICO.print} Print or save PDF</button></div>
        <div class="chip-row" id="status-chips" role="group" aria-label="Filter by status"></div></div>
      <p class="count" role="status"></p><div id="list"></div></div></div>`;
    const root = $(".paper"), setFind = onSearch("find", 180, t => { st.find = t; list(); });
    const resetFilters = (): void => { st.subject = "All"; st.status = "all"; st.find = ""; setFind(""); press(root, "s", "All"); list(); };
    buildSheet(); list(); $(".omr").classList.add("deal"); reveal(all(".q").slice(0, 6));

    const showAll = async (b: HTMLButtonElement): Promise<void> => {
      b.disabled = true; try { await need(); } catch { b.disabled = false; toast("The answers could not be loaded. Try again."); return; }
      st.show = !st.show; if (st.show) Object.keys(picks()).forEach(n => note(Number(n))); else st.revealed.clear();
      b.disabled = false; b.setAttribute("aria-pressed", String(st.show)); b.innerHTML = st.show ? ICO.eyeOff + " Hide all answers" : ICO.eye + " Show all answers";
      list(); toast(st.show ? "All answers shown" : "Answers hidden");
    };
    const revealOne = async (n: number, b: HTMLButtonElement): Promise<void> => {
      b.disabled = true; try { await need(); } catch { b.disabled = false; toast("The answer could not be loaded. Try again."); return; }
      st.revealed.add(n); note(n); redraw(n); unfold(n); flyMarks(n); maybe<HTMLInputElement>(`#q${n} input`)?.focus({ preventScroll: true });
    };
    const flag = (n: number): void => {
      const fl = flags(); if (fl.delete(n)) toast(`Question ${n} unflagged`); else { fl.add(n); toast(`Question ${n} flagged`); }
      saveFlags(fl); if (st.status === "flagged") list(); else { redraw(n); maybe(`#q${n} [data-flag]`)?.focus({ preventScroll: true }); }
    };
    const jump = (n: number): void => {
      if (!maybe(`#q${n}`)) resetFilters();
      const el = $(`#q${n}`); el.scrollIntoView({ block: "start" }); requestAnimationFrame(() => el.scrollIntoView({ block: "start" })); maybe<HTMLInputElement>("input", el)?.focus({ preventScroll: true });
      if (!calm()) $(".n", el).animate([{ scale: 1.5 }, { scale: 1 }], { duration: 420, easing: OUT });
    };
    root.addEventListener("click", e => {
      const b = hit<HTMLButtonElement>(e, "button,a"); if (!b) return; const { s, status, timer, setStep, flag: f, j, reveal: r } = b.dataset;
      if (s) { st.subject = s as typeof st.subject; press(root, "s", s); list(); }
      else if (status) { st.status = status as Status; list(); }
      else if (timer === "toggle") toggleTimer();
      else if (timer === "reset") { resetTimer(); toast("Timer reset to three hours"); }
      else if (setStep) go("paper", st.year, (st.variant + Number(setStep) + 10) % 10);
      else if (f) flag(Number(f));
      else if (j) { e.preventDefault(); jump(Number(j)); }
      else if (r) void revealOne(Number(r), b);
      else if (b.id === "toggle") void showAll(b);
      else if (b.id === "reset-filters") resetFilters();
      else if (b.id === "print") print();
      else if (b.id === "clear" && confirm("Clear all your saved answers and flags for this set?")) { savePicks({}); saveFlags(new Set()); list(); toast("Answers and flags cleared"); }
    });
    $<HTMLSelectElement>("#set-pick").addEventListener("change", e => go("paper", st.year, Number((e.target as HTMLSelectElement).value)));
    root.addEventListener("change", e => {
      const i = e.target; if (!(i instanceof HTMLInputElement) || i.type !== "radio") return;
      const n = Number(i.name.slice(1)), p = picks(), had = n in p; p[n] = Number(i.value); savePicks(p);
      if (known(n)) { if (!had) note(n); redraw(n); flyMarks(n); maybe<HTMLInputElement>(`#q${n} input:checked`)?.focus({ preventScroll: true }); }
      else { const fl = flags(); chips(p, fl); sheet(p, fl); }
    });
  };
}
