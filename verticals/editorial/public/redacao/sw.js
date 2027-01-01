// Service worker só da redacção. De propósito, só rede: rascunhos, fontes, sessões e aprovações nunca
// ficam guardados no aparelho. Sem ligação, mostra um aviso em vez da página de erro do navegador.
self.addEventListener("install", (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

const semLigacao = `<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>Sem ligação</title><style>body{font:16px/1.5 system-ui,sans-serif;max-width:420px;margin:12vh auto;padding:0 20px}a{display:inline-block;margin-top:8px;padding:12px 18px;border:1px solid;border-radius:8px;color:inherit;font-weight:600;text-decoration:none}</style></head><body><h1>Sem ligação à internet</h1><p>A redação precisa de ligação para abrir, guardar, aprovar e publicar. Nada foi enviado enquanto estiveste sem rede.</p><a href="">Tentar de novo</a></body></html>`;

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET" || request.mode !== "navigate") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || !/^\/redacao(\/|$)/.test(url.pathname)) return;
  event.respondWith(fetch(request).catch(() => new Response(semLigacao, {
    status: 503,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
    },
  })));
});
