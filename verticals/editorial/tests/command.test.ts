// Entrada da direcção a partir do painel (bilhete de uso único).
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { loginFromCommand, sessionFromToken } from "@/lib/auth-core";
import { landing, ticketIsValid } from "@/lib/command";
import { closeDb } from "@/lib/db";
import { closeOwner, type Newsroom, newsroom } from "./helpers/fixture";

let N: Newsroom, O: Newsroom;
beforeAll(async () => { N = await newsroom(); O = await newsroom(); });
afterAll(async () => { await closeDb(); await closeOwner(); });
afterEach(() => vi.unstubAllEnvs());
const T = "a".repeat(43);
const reply = (status: number, body: unknown) => vi.fn(async () => new Response(JSON.stringify(body), { status })) as unknown as typeof fetch;

describe("entrada pelo Command", () => {
  it("só aceita o que o painel confirma; sem painel configurado (ou sem https) nem pergunta", async () => {
    const f = reply(200, { ok: true });
    expect(await ticketIsValid(T, f)).toBe(false);
    vi.stubEnv("EDITORIAL_COMMAND_URL", "http://painel.invalid");
    expect(await ticketIsValid(T, f)).toBe(false);
    expect(f).not.toHaveBeenCalled();
    vi.stubEnv("EDITORIAL_COMMAND_URL", "https://painel.invalid");
    expect(await ticketIsValid("curto", f)).toBe(false);
    expect(f).not.toHaveBeenCalled();
    expect(await ticketIsValid(T, f)).toBe(true);
    expect(await ticketIsValid(T, reply(401, { ok: false }))).toBe(false);
    expect(await ticketIsValid(T, reply(200, { ok: "true" }))).toBe(false);
    expect(await ticketIsValid(T, (async () => { throw new Error("rede"); }) as typeof fetch)).toBe(false);
  });
  it("abre sessão só para a direcção, e só na publicação certa", async () => {
    const r = await loginFromCommand(N.users.admin!.email.toUpperCase(), N.slug);
    expect(r.ok).toBe(true);
    if (r.ok) expect(await sessionFromToken(r.token)).toMatchObject({ userId: N.users.admin!.id, role: "admin", publicationId: N.publicationId });
    expect((await loginFromCommand(N.users.journalist!.email, N.slug)).ok).toBe(false);
    expect((await loginFromCommand(N.users.admin!.email, O.slug)).ok).toBe(false);
    expect((await loginFromCommand("ninguem@exemplo.test", N.slug)).ok).toBe(false);
  });
  it("o destino fica dentro da redacção", () => {
    expect(landing("/redacao/pautas")).toBe("/redacao/pautas");
    for (const p of [null, "https://x.invalid", "//x.invalid", "/redacao/../x", "/redacao//x.invalid", "/redacao/entrar", "/outro"]) expect(landing(p)).toBe("/redacao");
  });
});
