import { createHash } from "node:crypto";
import { globSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { defineConfig, transformWithOxc, type Plugin } from "vite";

const here = import.meta.dirname, PAGES = ["index", "app", "signin", "signup", "verify", "reset", "account", "admin", "privacy", "terms", "404"];

/** <!-- name --> in a page is replaced by partials/name.html. */
const partials = (): Plugin => {
  const fill = (html: string): string => html.replace(/<!-- (\w+) -->/g, (_, name: string) => fill(readFileSync(resolve(here, "partials", `${name}.html`), "utf8")));
  return { name: "partials", transformIndexHtml: { order: "pre", handler: fill } };
};
/** theme.js has to run before the page is drawn, so it is a plain script and not part of the module bundle. */
const themeScript = (): Plugin => {
  const build = async (): Promise<string> => { const file = resolve(here, "src/theme.ts"); return (await transformWithOxc(readFileSync(file, "utf8"), file)).code; };
  return {
    name: "theme-script",
    configureServer(server) { server.middlewares.use("/theme.js", (_req, res) => { void build().then(code => { res.setHeader("Content-Type", "text/javascript"); res.end(code); }); }); },
    async generateBundle() { this.emitFile({ type: "asset", fileName: "theme.js", source: await build() }); },
  };
};
/** KaTeX lists three font formats; every browser this site supports reads the smallest one. */
const woff2Only = (): Plugin => ({
  name: "woff2-only", enforce: "pre",
  transform(code, id) { return id.includes("katex") && id.includes(".css") ? code.replace(/,url\([^)]*\.(?:woff|ttf)\) format\("[a-z]+"\)/g, "") : undefined; },
});
/** The parts of pdf.js that it loads by itself: fonts for files that carry none, and picture decoders. */
const pdfParts = (): Plugin => {
  const from = resolve(here, "node_modules/pdfjs-dist"), files = globSync(["standard_fonts/*", "wasm/{openjpeg,jbig2,qcms_bg}.wasm", "wasm/LICENSE*"], { cwd: from }).filter(f => !f.includes("QUICKJS"));
  return {
    name: "pdf-parts",
    configureServer(server) { server.middlewares.use("/pdf", (req, res) => { const f = files.find(f => `/${f.replaceAll("\\", "/")}` === req.url); if (f) res.end(readFileSync(resolve(from, f))); else { res.statusCode = 404; res.end(); } }); },
    generateBundle() { for (const f of files) this.emitFile({ type: "asset", fileName: `pdf/${f.replaceAll("\\", "/")}`, source: readFileSync(resolve(from, f)) }); },
  };
};
/** Records which sources web/ was built from, so a test can tell when somebody forgot to build. */
const fingerprint = (): Plugin => ({
  name: "fingerprint", apply: "build",
  closeBundle() {
    const files = globSync(["src/**/*.*", "partials/*.html", "public/**/*.*", "*.html", "vite.config.ts", "package-lock.json"], { cwd: here }).map(f => f.replaceAll("\\", "/")).sort(), h = createHash("sha256");
    for (const f of files) h.update(f + "\n" + readFileSync(resolve(here, f), "latin1").replaceAll("\r\n", "\n"), "latin1");
    h.update(readFileSync(resolve(here, "../neet/weak.json"), "latin1").replaceAll("\r\n", "\n"), "latin1");
    writeFileSync(resolve(here, "built.sha256"), h.digest("hex") + "\n");
  },
});
/** Clean addresses while developing: /app, /signin and so on, as neet/app.py serves them. */
const cleanUrls = (): Plugin => ({
  name: "clean-urls",
  configureServer(server) { server.middlewares.use((req, _res, next) => { const [path = "", q] = (req.url ?? "").split("?"); if (PAGES.includes(path.slice(1))) req.url = `${path}.html${q ? `?${q}` : ""}`; next(); }); },
});

export default defineConfig({
  root: here,
  plugins: [partials(), themeScript(), woff2Only(), pdfParts(), fingerprint(), cleanUrls()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8137" } },
  build: {
    outDir: "../web", emptyOutDir: true, target: "es2022", chunkSizeWarningLimit: 700, assetsInlineLimit: 0, modulePreload: { polyfill: false },
    rollupOptions: { input: Object.fromEntries(PAGES.map(p => [p, resolve(here, `${p}.html`)])) },
  },
});
