/** Shared by every public page: styles, the light and dark switch, and the buttons that depend on being signed in. */
import "./styles/app.css";
import "./styles/site.css";
import "./lib/beat";
import { all, maybe } from "./lib/dom";
import { isDark, setPref } from "./lib/prefs";
import type { Me } from "./lib/types";

const mode = maybe("#mode"), top = maybe("#top");
mode?.addEventListener("click", () => setPref("mode", isDark() ? "light" : "dark", mode));
addEventListener("scroll", () => top?.classList.toggle("scrolled", scrollY > 8), { passive: true });

if (all("[data-in]").length) fetch("/api/auth/me").then(r => r.json() as Promise<Me>).then(m => { // already signed in, or a personal copy with no accounts
  if (!m.user && m.accounts) return;
  all("[data-in]").forEach(x => { x.hidden = false; }); all("[data-out]").forEach(x => { x.hidden = true; });
}).catch(() => { /* leave the sign-up buttons */ });
