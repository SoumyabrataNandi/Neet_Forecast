/** Shared by every public page: styles, the theme switcher, and the buttons that depend on being signed in. */
import "./styles/app.css";
import "./styles/site.css";
import "./lib/beat";
import { all, maybe } from "./lib/dom";
import { wireThemePanel } from "./lib/prefs";
import type { Me } from "./lib/types";

const top = maybe("#top");
wireThemePanel();
addEventListener("scroll", () => top?.classList.toggle("scrolled", scrollY > 8), { passive: true });

if (all("[data-in]").length) fetch("/api/auth/me").then(r => r.json() as Promise<Me>).then(m => { // already signed in, or a personal copy with no accounts
  if (!m.user && m.accounts) return;
  all("[data-in]").forEach(x => { x.hidden = false; }); all("[data-out]").forEach(x => { x.hidden = true; });
}).catch(() => { /* leave the sign-up buttons */ });
