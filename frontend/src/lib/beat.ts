/** Counts a visit once, as the page closes: which page, how fast it appeared, how long its requests took. No cookie, no name, no address kept. */
const tabs = new Set<string>(), calls: Record<string, number[]> = {};
let shown = 0, sent = false;
export const sawTab = (tab: string): void => { tabs.add(tab); };

const observe = (type: string, each: (e: PerformanceEntry) => void): void => {
  try { new PerformanceObserver(l => l.getEntries().forEach(each)).observe({ type, buffered: true }); } catch { /* an older browser: that part is left out */ }
};
observe("paint", e => { if (!shown && e.name === "first-contentful-paint") shown = e.startTime; });
observe("largest-contentful-paint", e => { shown = e.startTime; });
observe("resource", e => {
  const r = e as PerformanceResourceTiming, name = /\/api\/([a-z-]+)/.exec(new URL(r.name).pathname)?.[1];
  if (name && name !== "beat" && r.transferSize !== 0) (calls[name] ??= []).push(Math.min(60000, Math.round(r.duration)));
});
document.addEventListener("visibilitychange", () => {
  if (sent || document.visibilityState !== "hidden") return; sent = true;
  for (const k in calls) calls[k] = calls[k]!.slice(0, 50);
  const body = { page: location.pathname, load: shown ? Math.min(600000, Math.round(shown)) : null, tabs: [...tabs].slice(0, 5), calls };
  try { navigator.sendBeacon("/api/beat", new Blob([JSON.stringify(body)], { type: "application/json" })); } catch { /* counting is never worth an error */ }
});
