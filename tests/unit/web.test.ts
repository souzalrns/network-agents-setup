import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest';

// Mock só o `fetch` do undici (usado por http_request) -- por omissao
// delega para a implementacao real (chama actual.fetch de facto), o que
// deixa a guarda de SSRF real correr para os testes que nao sobrepoem o
// mock; testes que precisam de uma resposta controlada usam
// mockResolvedValueOnce/mockImplementationOnce.
const { IP_PUBLICO } = vi.hoisted(() => ({ IP_PUBLICO: '93.184.215.14' }));
vi.mock('undici', async (importOriginal) => {
  const actual = await importOriginal<typeof import('undici')>();
  // IP público fictício -> servidor local, para testar redirects com a guarda real.
  const buildConnector: typeof actual.buildConnector = (options) => {
    const connect = actual.buildConnector(options);
    return (o, cb) => connect(o.hostname === IP_PUBLICO ? { ...o, hostname: '127.0.0.1' } : o, cb);
  };
  return { ...actual, buildConnector, fetch: vi.fn(actual.fetch) };
});

import dns from 'dns';
import http from 'http';
import type { AddressInfo } from 'net';
import { fetch as undiciFetch } from 'undici';
import { createWebTools } from '../../packages/mcp/src/tools/built-in/web';

function mockFetchOnce(html: string) {
  vi.mocked(undiciFetch).mockResolvedValueOnce({ text: async () => html } as any);
}

describe('scrape_webpage — parser DOM em vez de regex (CodeQL / path A6)', () => {
  it('selector com meta-caracteres de regex não quebra a execução', async () => {
    mockFetchOnce('<html><head><title>T</title></head><body><p>ok</p></body></html>');
    const tools = createWebTools();
    const scrape = tools.find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com', selector: '(a|a)*' });
    // Nao deve lancar/crashar o processo -- ou devolve isError, ou devolve
    // matches vazio (selector CSS invalido nao casa nada), nunca explode.
    expect(result).toBeDefined();
    expect(result.content).toBeDefined();
  });

  it('selector válido extrai conteúdo real de HTML conhecido', async () => {
    mockFetchOnce(
      '<html><head><title>Página de teste</title></head><body><p>primeiro</p><p>segundo</p></body></html>'
    );
    const tools = createWebTools();
    const scrape = tools.find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com', selector: 'p' });
    const parsed = JSON.parse(result.content[0].text);
    expect(parsed.title).toBe('Página de teste');
    expect(parsed.matches).toEqual(['primeiro', 'segundo']);
  });

  it('lê HTML mal formado como um browser e descodifica entidades', async () => {
    mockFetchOnce('<!doctype html><title>A &amp; B</title><p class="x">um<p class="x">dois &copy;<table><tr><td>c</table>');
    const scrape = createWebTools().find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com', selector: 'p.x, td' });
    const parsed = JSON.parse(result.content[0].text);
    expect(parsed.title).toBe('A & B');
    expect(parsed.matches).toEqual(['um', 'dois ©', 'c']);
  });

  it('HTML com 50 mil níveis não rebenta a pilha (GHSA de domutils/parse5)', async () => {
    mockFetchOnce(`<title>fundo</title>${'<div>'.repeat(50_000)}<b>fim</b>`);
    const scrape = createWebTools().find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com', selector: 'b' });
    expect(result.isError).toBeUndefined();
    expect(JSON.parse(result.content[0].text).matches).toEqual(['fim']);
  });

  it('erro real de rede não expõe detalhe interno (A18)', async () => {
    vi.mocked(undiciFetch).mockRejectedValueOnce(
      new Error('connect ECONNREFUSED 10.0.0.5:443 at /internal/secret/module.ts:12')
    );
    const tools = createWebTools();
    const scrape = tools.find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toBe('Erro ao processar página web');
    expect(result.content[0].text).not.toMatch(/10\.0\.0\.5/);
    expect(result.content[0].text).not.toMatch(/ECONNREFUSED/);
  });

  it('sem selector, devolve só o título', async () => {
    mockFetchOnce('<html><head><title>Sem selector</title></head><body><p>x</p></body></html>');
    const tools = createWebTools();
    const scrape = tools.find((t) => t.name === 'scrape_webpage')!;
    const result: any = await scrape.execute({ url: 'http://example.com' });
    const parsed = JSON.parse(result.content[0].text);
    expect(parsed.title).toBe('Sem selector');
    expect(parsed.matches).toBeUndefined();
  });
});

describe('scrape_webpage — guarda de SSRF', () => {
  const scrape = () => createWebTools().find((t) => t.name === 'scrape_webpage')!;
  let server: http.Server;
  let porta: number;
  let pedidos: string[];

  beforeEach(async () => {
    vi.mocked(undiciFetch).mockClear();
    pedidos = [];
    server = http.createServer((req, res) => {
      pedidos.push(req.url!);
      if (req.url === '/interno') res.writeHead(302, { location: `http://127.0.0.1:${porta}/segredo` }).end();
      else if (req.url === '/externo') res.writeHead(302, { location: '/pagina' }).end();
      else res.end(`<title>${req.url}</title>`);
    });
    await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
    porta = (server.address() as AddressInfo).port;
    vi.spyOn(dns, 'lookup').mockImplementation(((host: string, cb: any) =>
      cb(null, host === 'publico.test' ? IP_PUBLICO : '10.0.0.5', 4)) as any);
  });
  afterEach(async () => {
    vi.restoreAllMocks();
    server.closeAllConnections();
    await new Promise((ok) => server.close(ok));
  });

  it.each(['file:///etc/passwd', 'data:text/html,<title>x</title>', 'gopher://example.com'])(
    'esquema não permitido é rejeitado antes de qualquer rede: %s',
    async (url) => {
      const result: any = await scrape().execute({ url });
      expect(result.isError).toBe(true);
      expect(result.content[0].text).toMatch(/Scheme not allowed/);
      expect(undiciFetch).not.toHaveBeenCalled();
    }
  );

  it.each(['http://169.254.169.254/latest/meta-data', 'http://127.0.0.1/', 'http://10.0.0.5/', 'http://2130706433/', 'http://interno.test/'])(
    'endereço interno é bloqueado: %s',
    async (url) => {
      const result: any = await scrape().execute({ url });
      expect(result.isError).toBe(true);
      expect(result.content[0].text).toMatch(/SSRF bloqueado/);
    }
  );

  it('IPv6 interno é bloqueado', async () => {
    const result: any = await scrape().execute({ url: `http://[::1]:${porta}/` });
    expect(result.isError).toBe(true);
    expect(pedidos).toEqual([]);
  });

  it('redirect de um site público para um endereço interno é bloqueado', async () => {
    const result: any = await scrape().execute({ url: `http://publico.test:${porta}/interno` });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/SSRF bloqueado/);
    expect(pedidos).toEqual(['/interno']);
  });

  it('redirect entre páginas públicas continua a funcionar', async () => {
    const result: any = await scrape().execute({ url: `http://publico.test:${porta}/externo` });
    expect(result.isError).toBeUndefined();
    expect(JSON.parse(result.content[0].text).title).toBe('/pagina');
  });
});

describe('http_request — guarda de SSRF (A5)', () => {
  beforeEach(() => {
    vi.mocked(undiciFetch).mockClear();
  });

  it('esquema não permitido (file://) é rejeitado antes de qualquer rede', async () => {
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'file:///etc/passwd' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/Scheme not allowed/);
    expect(undiciFetch).not.toHaveBeenCalled();
  });

  it('esquema não permitido (gopher://) é rejeitado antes de qualquer rede', async () => {
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'gopher://example.com' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/Scheme not allowed/);
    expect(undiciFetch).not.toHaveBeenCalled();
  });

  it('URL interna (169.254.169.254, metadata cloud) é bloqueada pela guarda real', async () => {
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'http://169.254.169.254/latest/meta-data' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/SSRF bloqueado/);
  });

  it('URL interna (127.0.0.1) é bloqueada pela guarda real', async () => {
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'http://127.0.0.1/' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/SSRF bloqueado/);
  });

  it('URL interna (10.x.x.x, RFC1918) é bloqueada pela guarda real', async () => {
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'http://10.0.0.5/' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/SSRF bloqueado/);
  });

  it('redirect (3xx) é bloqueado, mesmo para um alvo externo legítimo', async () => {
    vi.mocked(undiciFetch).mockResolvedValueOnce({
      status: 302,
      ok: false,
      headers: { get: (h: string) => (h === 'location' ? 'http://169.254.169.254/' : null) },
    } as any);
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'https://example.com/redirect-me' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/Redirect blocked/);
  });

  it('URL legítima (mock 200 JSON) devolve o resultado normalmente', async () => {
    vi.mocked(undiciFetch).mockResolvedValueOnce({
      status: 200,
      ok: true,
      headers: { get: (h: string) => (h === 'content-type' ? 'application/json' : null) },
      json: async () => ({ hello: 'world' }),
    } as any);
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'https://example.com/api' });
    expect(result.isError).toBeUndefined();
    const parsed = JSON.parse(result.content[0].text);
    expect(parsed.status).toBe(200);
    expect(parsed.data).toEqual({ hello: 'world' });
  });

  it('timeout (>5s) é abortado e reportado como tal', async () => {
    vi.mocked(undiciFetch).mockImplementationOnce(
      (_url: any, init: any) =>
        new Promise((_resolve, reject) => {
          init.signal.addEventListener('abort', () => {
            const err: any = new Error('This operation was aborted');
            err.name = 'AbortError';
            reject(err);
          });
        })
    );
    const tools = createWebTools();
    const httpRequest = tools.find((t) => t.name === 'http_request')!;
    const result: any = await httpRequest.execute({ url: 'https://example.com/slow' });
    expect(result.isError).toBe(true);
    expect(result.content[0].text).toMatch(/Timeout after 5000ms/);
  }, 10000);
});
