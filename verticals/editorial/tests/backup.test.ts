// Cópia automática e reposição: o que sai da base volta igual, numa base vazia, com um dono que não é superutilizador.
import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import postgres from "postgres";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { POST } from "@/app/api/cron/copia/route";
import { backupPublication, KEEP, type Store } from "@/lib/backup-auto";
import { closeDb } from "@/lib/db";
import { saveMedia } from "@/lib/media";
import { createStory, transition, updateStory } from "@/lib/stories";
import { closeOwner, type Newsroom, newsroom, ownerDb } from "./helpers/fixture";

const PNG = Uint8Array.from(Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64"));
const HOST = process.env.EDITORIAL_TEST_PG ?? "127.0.0.1:55432";
const ADMIN = `postgres://postgres:postgres@${HOST}/postgres`;
let N: Newsroom;
beforeAll(async () => { N = await newsroom(); });
afterAll(async () => { await closeDb(); await closeOwner(); });

function memory(corrupt = false) {
  const files = new Map<string, Buffer>();
  const store: Store = {
    put: async (p, b) => void files.set(p, Buffer.from(b as string)),
    list: async (prefix) => [...files.keys()].filter((k) => k.startsWith(prefix)).sort(),
    read: async (p) => (corrupt ? "outra coisa" : files.get(p)?.toString("utf8") ?? null),
    del: async (ps) => ps.forEach((p) => files.delete(p)),
  };
  return { files, store };
}

describe("cópia automática", () => {
  it("guarda o texto e as imagens, só envia cada imagem uma vez e mantém as últimas 30", async () => {
    const id = await saveMedia(N.as("journalist"), { bytes: PNG, filename: "p.png", alt: "Ponte", credit: "Ana" });
    const { files, store } = memory();
    const day = (n: number) => new Date(Date.UTC(2027, 0, 1 + n));
    expect(await backupPublication(N.users.admin!.email, N.slug, store, day(0))).toMatchObject({ path: `${N.slug}/copias/2027-01-01.json`, images: 1 });
    expect(files.get(`${N.slug}/media/${id}`)?.equals(Buffer.from(PNG))).toBe(true);
    for (let i = 1; i <= KEEP; i++) expect((await backupPublication(N.users.admin!.email, N.slug, store, day(i))).images).toBe(0);
    const copies = await store.list(`${N.slug}/copias/`);
    expect(copies).toHaveLength(KEEP);
    expect(copies[0]).toContain("2027-01-02");
  });
  it("falha com estrondo se a cópia lida de volta for diferente, e recusa quem não é da direcção", async () => {
    await expect(backupPublication(N.users.admin!.email, N.slug, memory(true).store)).rejects.toThrow(/diferente/);
    await expect(backupPublication(N.users.journalist!.email, N.slug, memory().store)).rejects.toThrow(/direção/);
    await expect(backupPublication("ninguem@exemplo.test", N.slug, memory().store)).rejects.toThrow(/não pertence/);
  });
  it("a tarefa exige o segredo", async () => {
    expect((await POST(new Request("http://x.invalid", { method: "POST" }))).status).toBe(401);
  });
});

describe("repor a cópia", () => {
  it("numa base vazia fica tudo igual; numa base com dados recusa e não muda nada", async () => {
    const j = N.as("journalist"), e = N.as("editor");
    const s = await createStory(j, { title: "Peça publicada", sectionId: N.sectionId, propose: true });
    await transition(e, s.id, "pitch_approved");
    await updateStory(e, s.id, { assignee_id: N.users.journalist!.id });
    await transition(j, s.id, "writing");
    await updateStory(j, s.id, { body: "Texto com «acentos» e \\barras\\." });
    await transition(j, s.id, "in_review"); await transition(e, s.id, "approved"); await transition(e, s.id, "published");
    const { files, store } = memory();
    const { path } = await backupPublication(N.users.admin!.email, N.slug, store);
    const dir = mkdtempSync(join(tmpdir(), "copia-"));
    writeFileSync(join(dir, "copia.json"), files.get(path)!);
    for (const [k, v] of files) if (k.includes("/media/")) writeFileSync(join(dir, k.split("/").pop()!), v);

    const a = postgres(ADMIN, { max: 1, onnotice: () => {} });
    await a.unsafe("drop database if exists editorial_restore with (force)");
    await a.unsafe("drop role if exists dono_restore");
    await a.unsafe("create role dono_restore login createrole password 'dono'");
    await a.unsafe("grant editorial_app to dono_restore with admin option");
    await a.unsafe("create database editorial_restore owner dono_restore");
    const url = `postgres://dono_restore:dono@${HOST}/editorial_restore`;
    const run = (...args: string[]) => spawnSync("node", args, { encoding: "utf8", env: { ...process.env, EDITORIAL_MIGRATION_URL: url } });
    const mig = run("db/migrate.mjs");
    expect(mig.stderr + mig.stdout).toContain("migrações em dia");
    const sem = run("db/restore.mjs", join(dir, "copia.json"));
    expect(sem.status).toBe(1);
    expect(sem.stderr).toContain("falta a imagem");
    const r = run("db/restore.mjs", join(dir, "copia.json"), dir);
    expect(r.stderr).toBe("");
    expect(r.stdout).toContain("cópia reposta");

    const to = postgres(url, { max: 1, onnotice: () => {} }), from = ownerDb();
    const dump = JSON.parse(files.get(path)!.toString("utf8")) as Record<string, unknown>;
    for (const t of Object.keys(dump).filter((k) => Array.isArray(dump[k]) && k !== "users")) {
      const q = (own: boolean) => `select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text), '[]') as r from editorial.${t} x${own ? ` where ${t === "publications" ? "id" : "publication_id"} = '${N.publicationId}'` : ""}`;
      const [A] = await from.unsafe(q(true)), [B] = await to.unsafe(q(false));
      expect(B!.r, t).toEqual(A!.r);
    }
    const [off] = await to`select count(*)::int as n from pg_trigger t join pg_class c on c.oid = t.tgrelid join pg_namespace s on s.oid = c.relnamespace where s.nspname = 'editorial' and t.tgenabled = 'D'`;
    expect(off!.n).toBe(0); // as regras voltam a ficar ligadas
    const again = run("db/restore.mjs", join(dir, "copia.json"), dir);
    expect(again.status).toBe(1);
    expect(again.stderr).toContain("já tem publicações");
    await to.end(); await a.unsafe("drop database editorial_restore with (force)");
    await a.unsafe("drop role dono_restore"); await a.end();
  }, 60_000);
});
