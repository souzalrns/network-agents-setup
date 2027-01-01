/**
 * Entrada a partir do painel de direcção (LRNS Command). O painel dá um bilhete de uso único a quem já tem
 * sessão lá; aqui confirma-se com o próprio painel, de servidor para servidor. Sem EDITORIAL_COMMAND_URL, não existe.
 */
const TICKET = /^[A-Za-z0-9_-]{43}$/;

export function commandUrl(): URL | null {
  try {
    const u = new URL(process.env.EDITORIAL_COMMAND_URL ?? "");
    return u.protocol === "https:" ? u : null;
  } catch {
    return null;
  }
}

export async function ticketIsValid(ticket: string, fetcher: typeof fetch = fetch): Promise<boolean> {
  const base = commandUrl();
  if (!base || !TICKET.test(ticket)) return false;
  try {
    const r = await fetcher(new URL("/api/command/redacao/validar", base), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ bilhete: ticket }),
      redirect: "error", cache: "no-store", signal: AbortSignal.timeout(10_000),
    });
    return r.ok && ((await r.json()) as { ok?: unknown }).ok === true;
  } catch {
    return false;
  }
}

/** Só caminhos simples da redacção: nunca outro sítio, nem de volta à entrada. */
export const landing = (path: string | null): string =>
  {
  const [root, area, ...rest] = (path ?? "").split("/").slice(1);
  return root === "redacao" && area && area !== "entrar" && !rest.length && /^[a-z-]+$/.test(area) ? `/redacao/${area}` : "/redacao";
};
