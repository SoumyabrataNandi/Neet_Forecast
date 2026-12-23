/** Turns printed text and formulas into words a browser voice can say. Nothing here changes what is shown. */
const GREEK: Record<string, string> = { α: "alpha", β: "beta", γ: "gamma", δ: "delta", ε: "epsilon", η: "eta", θ: "theta", κ: "kappa", λ: "lambda", μ: "mu", µ: "mu", ν: "nu", π: "pi", ρ: "rho", σ: "sigma", τ: "tau", φ: "phi", ϕ: "phi", χ: "chi", ψ: "psi", ω: "omega", Δ: "delta", "∆": "delta", Λ: "lambda", Σ: "sigma", Φ: "phi", Ψ: "psi", Ω: "ohm" };
const SIGNS: Record<string, string> = { "=": " equals ", "×": " times ", "→": " gives ", "⟶": " gives ", "⇌": " in equilibrium with ", "≈": " is about ", "~": " about ", "∼": " about ", "<": " is less than ", ">": " is greater than ", "≤": " is at most ", "≥": " is at least ", "±": " plus or minus ", "+": " plus ", "∝": " is proportional to ", "∞": " infinity ", "√": " root ", "≠": " is not equal to ", "%": " percent " };

const power = (p: string): string => {
  if (p === "+") return " plus"; if (p === "-") return " minus";
  const n = p.replace(/[+-]/g, ""); if (/[+-]$/.test(p)) return ` ${n} ${p.endsWith("+") ? "plus" : "minus"}`;
  return p === "2" ? " squared" : p === "3" ? " cubed" : ` to the power ${p.startsWith("-") ? "minus " : ""}${n}`;
};
const SHOUTS = /^(?:DNA|RNA|ATP|NADH?|PCR|AIDS|HIV|ELISA|ABO|BOD|IUPAC|SI|II|III|IV|VI|VII|VIII|IX|[A-Z])$/;

export function words(text: string): string {
  let t = text;
  if (!/[a-z]/.test(t)) t = t.replace(/[A-Z]+/g, w => (SHOUTS.test(w) ? w : w.toLowerCase())); // a heading in capitals would be spelled out
  t = t.replace(/[⁰¹²³⁴-⁹⁺⁻ⁿ]+/g, p => "^" + [...p].map(c => "0123456789+-n"["⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ".indexOf(c)]).join("") + " ").replace(/[₀-₉]/g, c => String(c.charCodeAt(0) - 0x2080));
  t = t.replace(/\bFigs?\.?\s*(?=\d)/g, "Figure ").replace(/\bEqs?\.\s*/g, "Equation ").replace(/\bSec\.\s*(?=\d)/g, "Section ").replace(/\bi\.\s?e\.,?/g, "that is,").replace(/\be\.\s?g\.,?/g, "for example,").replace(/\bviz\.,?/g, "namely,").replace(/\bvs\.?(?=\s)/g, "versus")
    .replace(/\s*°\s?C\b/g, " degrees Celsius").replace(/\s*°/g, " degrees")
    .replace(/(\w)\*(?!\w)/g, "$1").replace(/[•*|_]/g, " ")
    .replace(/\^([+-]?(?:n|\d*)[+-]?)/g, (_, p: string) => (p ? power(p) : " "))
    .replace(/(\d)\s?[–—:]\s?(?=\d)/g, "$1 to ").replace(/([=(<>×]\s?)[-–−]\s?(?=[\w√])/g, "$1 minus ").replace(/\s−\s?/g, " minus ").replace(/\s[–—]\s/g, ", ")
    .replace(/\+\/-/g, " plus or minus ")
    .replace(/[=×→⟶⇌≈~∼<>≤≥±+∝∞√≠%]/g, s => SIGNS[s] ?? " ").replace(/[αβγδεηθκλμµνπρστφϕχψωΔ∆ΛΣΦΨΩΩ]/g, s => ` ${GREEK[s] ?? ""} `);
  return t.replace(/\s+/g, " ").replace(/ ([,.;:?!)])/g, "$1").trim();
}

const NAMES: Record<string, string> = { times: "times", cdot: "times", propto: "is proportional to", approx: "is about", pm: "plus or minus", mp: "minus or plus", ge: "is at least", le: "is at most", geq: "is at least", leq: "is at most", ne: "is not equal to", neq: "is not equal to", circ: "degrees", sin: "sine", cos: "cos", tan: "tan", cot: "cot", log: "log", ln: "natural log", sum: "the sum of", int: "the integral of", infty: "infinity", to: "to", rightarrow: "gives", varepsilon: "epsilon", varphi: "phi", Omega: "ohm" };
/** A formula, read the way a teacher would say it. */
export function formula(tex: string): string {
  const T = tex.match(/\\[a-zA-Z]+|\\.|[{}^_]|\d+(?:\.\d+)?|\S/g) ?? []; let i = 0;
  const arg = (digit = false): string => {
    const x = T[i]; if (x === undefined) return "";
    if (x === "{") { i++; const s = run("}"); i++; return s; }
    if (digit && /^\d\d/.test(x)) { T[i] = x.slice(1); return x[0]!; } // \frac12 and x_1v use one character
    return atom();
  };
  const atom = (): string => {
    const x = T[i++] ?? "";
    if (x === "{") { const s = run("}"); i++; return s; }
    if (x === "^") {
      const bare = T[i] !== "{", s = arg(bare).trim();
      return s === "2" ? "squared" : s === "3" ? "cubed" : s === "degrees" ? "degrees" : s === "plus" || s === "minus" ? s : `to the power ${s}`;
    }
    if (x === "_") {
      const rest: string[] = T.slice(i), end = i + rest.indexOf("}"), name = rest[0] === "{" ? rest.slice(1, end - i) : [];
      if (name.length > 1 && name.every(c => /^[a-zA-Z]$/.test(c))) { i = end + 1; return name.join(""); } // v_{max}
      return arg(T[i] !== "{");
    }
    if (x === "=") return "equals"; if (x === "+") return "plus"; if (x === "-" || x === "−") return "minus"; if (x === "/") return "over"; if (x === "<") return "is less than"; if (x === ">") return "is greater than";
    if (!x.startsWith("\\")) return /[()[\]|,]/.test(x) ? (x === "," ? "," : "") : x;
    const n = x.slice(1);
    if (/^[td]?frac$/.test(n)) { const a = arg(true), b = arg(true); return a === "1" && b === "2" ? "half" : `${a} over ${b},`; }
    if (n === "sqrt") return `root ${arg(true)}`;
    if (n === "vec") return `vector ${arg()}`; if (n === "bar" || n === "overline") return `${arg()} bar`; if (n === "hat") return `${arg()} hat`;
    if (/^(?:text|mathrm|mathbf|operatorname)$/.test(n)) return arg();
    if (/^(?:left|right|big|Big|quad|qquad|[^a-zA-Z])$/.test(n)) return "";
    return NAMES[n] ?? n.toLowerCase();
  };
  const run = (end = ""): string => { const out: string[] = []; while (i < T.length && T[i] !== end) out.push(atom()); return out.filter(Boolean).join(" "); };
  return run().replace(/ ,/g, ",").replace(/,+(?=\s*(?:,|$))/g, "").replace(/\s+/g, " ").trim();
}

/** What an element says, with its formulas in words. */
export function spoken(el: Element): string {
  const c = el.cloneNode(true) as Element;
  c.querySelectorAll(".katex").forEach(k => k.replaceWith(` ${formula(k.querySelector("annotation")?.textContent ?? "")} `));
  c.querySelectorAll("sup").forEach(s => s.replaceWith("^" + (s.textContent ?? "").replace(/[−–]/g, "-") + " "));
  return words(c.textContent ?? "");
}

/** Browsers cut a long utterance short, so it goes out in parts that end where a reader would pause. */
export function parts(text: string, most: number): string[] {
  const out: string[] = []; let t = text;
  while (t.length > most) {
    const head = t.slice(0, most), at = Math.max(...[...head.matchAll(/[.;:,?!)] /g)].map(m => m.index + 2).filter(n => n > most * 0.35), 0) || head.lastIndexOf(" ") + 1 || most;
    out.push(t.slice(0, at).trim()); t = t.slice(at);
  }
  if (/[\p{L}\d]/u.test(t)) out.push(t.trim());
  return out;
}
