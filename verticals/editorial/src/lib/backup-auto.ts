import { get, list, put, del } from "@vercel/blob";
import { exportPublication } from "./backup";
import type { Role } from "./context";
import { humanCtx } from "./context";
import { db } from "./db";
import { readMedia } from "./media";

/**
 * Cópia de segurança diária para um armazenamento PRIVADO fora da base (Vercel Blob, plano gratuito).
 * O conteúdo é o mesmo do botão «Descarregar cópia» (sem palavras-passe, sessões nem tokens) mais as imagens,
 * que se enviam uma só vez cada. Ficam as últimas 30 cópias. Repor: db/restore.mjs.
 */
export interface Store {
  put(path: string, body: string | Uint8Array, type: string): Promise<void>;
  list(prefix: string): Promise<string[]>;
  read(path: string): Promise<string | null>;
  del(paths: string[]): Promise<void>;
}
export const KEEP = 30;

export const blobStore: Store = {
  async put(path, body, type) {
    await put(path, typeof body === "string" ? body : Buffer.from(body), { access: "private", contentType: type, addRandomSuffix: false, allowOverwrite: true });
  },
  async list(prefix) {
    const out: string[] = [];
    let cursor: string | undefined;
    do {
      const r = await list({ prefix, cursor, limit: 1000 });
      out.push(...r.blobs.map((b) => b.pathname));
      cursor = r.hasMore ? r.cursor : undefined;
    } while (cursor);
    return out.sort();
  },
  async read(path) {
    const r = await get(path, { access: "private", useCache: false });
    return r?.statusCode === 200 ? new Response(r.stream).text() : null;
  },
  async del(paths) { if (paths.length) await del(paths); },
};

export const backupConfigured = () => Boolean(process.env.BLOB_READ_WRITE_TOKEN || process.env.BLOB_STORE_ID);

export async function backupPublication(email: string, slug: string, store: Store = blobStore, now = new Date()) {
  const sql = db();
  const [user] = await sql<{ id: string; name: string }[]>`select id, name from editorial.auth_user_by_email(${email.trim().toLowerCase()})`;
  const [m] = user ? (await sql<{ publication_id: string; slug: string; role: Role }[]>`select * from editorial.auth_memberships(${user.id})`).filter((x) => x.slug === slug) : [];
  if (!user || !m) throw new Error("a conta de direcção não pertence a esta publicação");
  // exportPublication recusa quem não for da direcção e o RLS limita a leitura a esta publicação
  const ctx = humanCtx(m.publication_id, user.id, m.role, user.name);
  const data = await exportPublication(ctx);
  const text = JSON.stringify(data);
  const path = `${slug}/copias/${now.toISOString().slice(0, 10)}.json`;

  // primeiro as imagens: a cópia do dia nunca refere uma imagem que não esteja guardada
  const have = new Set(await store.list(`${slug}/media/`));
  let images = 0;
  for (const { id } of data.media as { id: string }[]) {
    const p = `${slug}/media/${id}`;
    if (have.has(p)) continue;
    const img = await readMedia(ctx, id);
    if (!img) throw new Error(`imagem ${id} ilegível`);
    await store.put(p, img.bytes, img.content_type);
    images++;
  }
  await store.put(path, text, "application/json");
  if ((await store.read(path)) !== text) throw new Error("a cópia lida de volta é diferente da enviada");
  const old = (await store.list(`${slug}/copias/`)).slice(0, -KEEP);
  await store.del(old);
  return { path, bytes: Buffer.byteLength(text), images, removed: old.length, stories: (data.stories as unknown[]).length };
}

/** Data da última cópia automática (AAAA-MM-DD), ou null. Nunca falha a página. */
export async function lastBackup(slug: string, store: Store = blobStore): Promise<string | null> {
  if (!backupConfigured()) return null;
  try {
    return (await store.list(`${slug}/copias/`)).at(-1)?.match(/(\d{4}-\d\d-\d\d)\.json$/)?.[1] ?? null;
  } catch (e) {
    console.error("[cópia]", (e as Error).message);
    return null;
  }
}
