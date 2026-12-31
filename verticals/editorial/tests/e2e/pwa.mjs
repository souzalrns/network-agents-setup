// Redacção instalável: manifesto, ícones, service worker, aviso sem ligação e nada guardado no aparelho.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3100";
const ADMIN = { email: process.env.E2E_ADMIN_EMAIL ?? "direcao@exemplo.invalid", password: process.env.E2E_ADMIN_PASSWORD ?? "redacao-local-123" };
const results = [];
const check = (name, ok, detail = "") => { results.push(!!ok); console.log(`${ok ? "PASSOU" : "FALHOU"}  ${name}${detail ? `  (${detail})` : ""}`); };

const browser = await chromium.launch();
try {
  const res = await fetch(`${BASE}/redacao/manifest.webmanifest`);
  const m = await res.json();
  check("manifesto com início, âmbito e ecrã inteiro", res.ok && m.start_url === "/redacao" && m.scope === "/redacao" && m.display === "standalone", m.name);
  for (const icon of m.icons) {
    const r = await fetch(`${BASE}${icon.src}`);
    const b = Buffer.from(await r.arrayBuffer());
    const dim = b.toString("latin1", 1, 4) === "PNG" ? `${b.readUInt32BE(16)}x${b.readUInt32BE(20)}` : "não é PNG";
    check(`ícone ${icon.src} (${icon.purpose})`, dim === icon.sizes, dim);
  }
  check("tamanho de ícone desconhecido dá 404", (await fetch(`${BASE}/redacao/icone/9999`)).status === 404);

  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/redacao/entrar`);
  const scope = await page.evaluate(async () => (await navigator.serviceWorker.ready).scope);
  check("service worker activo só na redação", scope === `${BASE}/redacao`, scope);
  await page.fill("#email", ADMIN.email); await page.fill("#password", ADMIN.password);
  await page.click("button[type=submit]"); await page.waitForURL(`${BASE}/redacao`);
  await page.reload();
  check("a sessão funciona com o service worker a controlar a página", await page.locator(".nr-top").isVisible() && await page.evaluate(() => !!navigator.serviceWorker.controller));
  const cdp = await ctx.newCDPSession(page);
  const errors = (await cdp.send("Page.getInstallabilityErrors")).installabilityErrors.map((e) => e.errorId).filter((e) => e !== "in-incognito");
  check("o Chrome considera a redação instalável", errors.length === 0, errors.join(", "));

  await ctx.setOffline(true);
  await page.locator(".offline-bar").waitFor({ timeout: 3000 });
  check("aviso visível quando a ligação cai", true);
  await page.goto(`${BASE}/redacao/pautas`).catch(() => {});
  check("abrir uma página sem ligação mostra o aviso próprio", await page.getByRole("heading", { name: "Sem ligação à internet" }).isVisible());
  await ctx.setOffline(false);
  await page.getByRole("link", { name: "Tentar de novo" }).click();
  await page.locator(".nr-top").waitFor();
  check("«Tentar de novo» volta à página pedida", page.url() === `${BASE}/redacao/pautas`, page.url());
  check("nada da redação fica guardado no aparelho", (await page.evaluate(() => caches.keys())).length === 0);
  await page.goto(`${BASE}/`);
  check("o site público não é controlado pela redação", await page.evaluate(() => !navigator.serviceWorker.controller) && await page.locator("link[rel=manifest]").count() === 0);

  const ios = await browser.newContext({ viewport: { width: 390, height: 844 }, userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1" });
  const ip = await ios.newPage();
  await ip.goto(`${BASE}/redacao/entrar`);
  check("no iPhone aparecem as instruções de instalação", await ip.getByText("Adicionar ao ecrã principal").isVisible());
  if (process.env.E2E_SHOTS) await ip.screenshot({ path: `${process.env.E2E_SHOTS}/entrar.png` });
} catch (e) {
  check("execução sem excepções", false, e.message);
} finally {
  await browser.close();
}
const failed = results.filter((x) => !x).length;
console.log(`\n${results.length - failed}/${results.length} verificações passaram`);
process.exit(failed ? 1 : 0);
