// Repõe uma cópia de segurança (JSON de «Descarregar cópia» ou da cópia diária) numa base VAZIA já migrada.
// Uso: EDITORIAL_MIGRATION_URL=<dono> node db/restore.mjs copia.json [pasta-das-imagens]
//   pasta-das-imagens: um ficheiro por imagem, com o id como nome (a pasta <publicação>/media do armazenamento).
// As palavras-passe não vão na cópia: depois de repor, corre db/provision.mjs ou gera links de recuperação.
// Tudo numa transacção: ou entra inteira, ou não entra nada. Recusa uma base que já tenha publicações.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import postgres from "postgres";

const [file, mediaDir] = process.argv.slice(2);
const url = process.env.EDITORIAL_MIGRATION_URL;
if (!file || !url) { console.error("Uso: EDITORIAL_MIGRATION_URL=… node db/restore.mjs copia.json [pasta-das-imagens]"); process.exit(1); }
const data = JSON.parse(readFileSync(file, "utf8"));
if (data.format !== "editorial-backup/1") { console.error("Formato desconhecido."); process.exit(1); }

// ordem das dependências; a cópia traz as mesmas tabelas (src/lib/backup.ts)
const ORDER = ["publications", "users", "sections", "pages", "memberships", "stories", "media", "story_versions", "story_events",
  "comments", "claims", "sources", "story_sources", "story_refs", "agent_outputs", "feed_sources", "feed_items",
  "distribution_items", "corrections", "story_drafts", "subscribers"];
const missing = Object.keys(data).filter((k) => Array.isArray(data[k]) && !ORDER.includes(k));
if (missing.length) { console.error("Tabelas que esta versão não sabe repor:", missing.join(", ")); process.exit(1); }

const sql = postgres(url, { max: 1, onnotice: () => {}, connection: { search_path: "editorial, public" } });
try {
  await sql.begin(async (tx) => {
    await tx`set local search_path = editorial, public`;
    const [{ n }] = await tx`select count(*)::int as n from publications`;
    if (n) throw new Error("a base já tem publicações: repõe só numa base vazia");
    // as regras de fluxo valem para pessoas a trabalhar, não para repor um estado que já as cumpriu
    for (const t of ORDER) await tx.unsafe(`alter table ${t} disable trigger user`);
    for (const t of ORDER) {
      const rows = (data[t] ?? []).map((r) => {
        if (t === "users") return { ...r, password_hash: "!" }; // inválida de propósito: ninguém entra com ela
        if (t !== "media") return r;
        const p = mediaDir && join(mediaDir, r.id);
        if (!p || !existsSync(p)) throw new Error(`falta a imagem ${r.id}`);
        return { ...r, publication_id: data.publication_id, bytes: `\\x${readFileSync(p).toString("hex")}` };
      });
      if (!rows.length) continue;
      const cols = (await tx`select column_name as c from information_schema.columns
        where table_schema = 'editorial' and table_name = ${t} and is_generated = 'NEVER'`).map((x) => x.c).filter((c) => c in rows[0]);
      const list = cols.map((c) => `"${c}"`).join(", ");
      await tx.unsafe(`insert into ${t} (${list}) overriding system value select ${list} from jsonb_populate_recordset(null::${t}, $1::text::jsonb)`, [JSON.stringify(rows)]);
      for (const { c } of await tx`select column_name as c from information_schema.columns
        where table_schema = 'editorial' and table_name = ${t} and is_identity = 'YES'`) {
        await tx.unsafe(`select setval(pg_get_serial_sequence('editorial.${t}', '${c}'), (select max("${c}") from ${t}))`);
      }
      console.log(`${t}: ${rows.length}`);
    }
    for (const t of ORDER) await tx.unsafe(`alter table ${t} enable trigger user`);
  });
  console.log("cópia reposta");
} catch (e) {
  console.error("nada foi alterado:", e.message);
  process.exitCode = 1;
} finally {
  await sql.end();
}
