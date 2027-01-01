// Preparação da base de dados durante o build (Vercel: script `vercel-build`). Só corre com EDITORIAL_PROVISION=1:
// sem isso não faz nada, e o build segue normalmente.
// 1. aplica as migrações em falta (db/migrate.mjs) com a ligação do DONO;
// 2. deixa o papel editorial_app entrar, com a palavra-passe derivada (db/app-url.mjs);
// 3. semeia a publicação a partir de EDITORIAL_SEED_JSON (o conteúdo), EDITORIAL_SEED_URL (https) ou EDITORIAL_SEED_FILE,
//    validado antes (db/validate-seed.mjs), com a conta de administração de EDITORIAL_ADMIN_EMAIL/PASSWORD.
// Idempotente: pode correr em todos os builds; a sementeira só corre se a publicação ainda não existir.
// Nunca imprime ligações nem palavras-passe.
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import postgres from "postgres";
import { APP_ROLE, derivedAppPassword, ownerDatabaseUrl } from "./app-url.mjs";

if (process.env.EDITORIAL_PROVISION !== "1") {
  console.log("[preparação] EDITORIAL_PROVISION não está a 1: nada a fazer.");
  process.exit(0);
}
// Uma pré-visualização (outro ramo) usa a mesma base: nunca lhe aplica migrações nem muda o papel.
if (process.env.VERCEL_ENV && process.env.VERCEL_ENV !== "production") {
  console.log("[preparação] pré-visualização: a base não é tocada.");
  process.exit(0);
}
const here = dirname(fileURLToPath(import.meta.url));
const owner = ownerDatabaseUrl();
if (!owner) {
  console.error("[preparação] Falta a ligação do dono (EDITORIAL_MIGRATION_URL, DATABASE_URL_UNPOOLED ou POSTGRES_URL_NON_POOLING).");
  process.exit(1);
}
const run = (script, env) => {
  const r = spawnSync(process.execPath, [join(here, script)], { stdio: "inherit", env: { ...process.env, ...env } });
  if (r.status !== 0) { console.error(`[preparação] ${script} falhou.`); process.exit(1); }
};

run("migrate.mjs", { EDITORIAL_MIGRATION_URL: owner });

const sql = postgres(owner, { max: 1, onnotice: () => {} });
try {
  // a palavra-passe vai como literal escapado pelo próprio Postgres (format %L): nunca concatenada à mão
  const [{ stmt }] = await sql`select format('alter role %I login password %L', ${APP_ROLE}::text, ${derivedAppPassword(owner)}::text) as stmt`;
  await sql.unsafe(stmt);
  console.log("[preparação] papel editorial_app pronto.");
} finally {
  await sql.end();
}

let seedFile = process.env.EDITORIAL_SEED_FILE;
let seedText = process.env.EDITORIAL_SEED_JSON;
// EDITORIAL_SEED_URL: o ficheiro de sementeira publicado noutro sítio (ex.: o raw do repositório onde vive a marca),
// só por https; assim a configuração da publicação tem um único sítio e não se copia para variáveis.
if (!seedText && process.env.EDITORIAL_SEED_URL) {
  const u = new URL(process.env.EDITORIAL_SEED_URL);
  if (u.protocol !== "https:") { console.error("[preparação] EDITORIAL_SEED_URL tem de ser https."); process.exit(1); }
  const r = await fetch(u, { signal: AbortSignal.timeout(20_000) });
  if (!r.ok) { console.error(`[preparação] não consegui obter a sementeira (${r.status}).`); process.exit(1); }
  seedText = await r.text();
  console.log(`[preparação] sementeira obtida de ${u.host}${u.pathname}`);
}
if (seedText) {
  seedFile = join(mkdtempSync(join(tmpdir(), "seed-")), "seed.json");
  writeFileSync(seedFile, seedText);
}
// A sementeira é INICIAL: depois de a publicação existir, quem manda é a redacção (Configuração, Editorias).
// Por isso, num build normal só se semeia uma publicação que ainda não existe; EDITORIAL_SEED_FORCE=1 obriga
// (por exemplo, para acrescentar pautas novas do ficheiro, que nunca substituem as existentes).
if (seedFile && process.env.EDITORIAL_SEED_FORCE !== "1") {
  const slug = JSON.parse(readFileSync(seedFile, "utf8"))?.publication?.slug;
  const check = postgres(owner, { max: 1, onnotice: () => {} });
  try {
    const [hit] = await check`select 1 from editorial.publications where slug = ${String(slug ?? "")}`;
    if (hit) {
      console.log(`[preparação] a publicação «${slug}» já existe: a sementeira não volta a correr (EDITORIAL_SEED_FORCE=1 para obrigar).`);
      seedFile = undefined;
    }
  } finally {
    await check.end();
  }
}
if (seedFile) run("seed.mjs", { EDITORIAL_MIGRATION_URL: owner, EDITORIAL_SEED_FILE: seedFile });
else if (!process.env.EDITORIAL_SEED_JSON && !process.env.EDITORIAL_SEED_URL && !process.env.EDITORIAL_SEED_FILE) {
  console.log("[preparação] sem EDITORIAL_SEED_JSON, EDITORIAL_SEED_URL nem EDITORIAL_SEED_FILE: sem sementeira.");
}

// Confirma que a conta de direcção da configuração existe e tem esse papel (a entrada pelo painel depende dela).
// Só diz sim ou não: nunca o email.
if (process.env.EDITORIAL_ADMIN_EMAIL && process.env.EDITORIAL_DEFAULT_PUBLICATION) {
  const c = postgres(owner, { max: 1, onnotice: () => {} });
  try {
    const [hit] = await c`select m.role::text as role from editorial.memberships m
      join editorial.users u on u.id = m.user_id join editorial.publications p on p.id = m.publication_id
      where u.email = ${process.env.EDITORIAL_ADMIN_EMAIL.trim().toLowerCase()} and u.disabled_at is null
        and p.slug = ${process.env.EDITORIAL_DEFAULT_PUBLICATION} and m.role in ('admin', 'director')`;
    const [n] = await c`select count(*)::int as total, count(*) filter (where state = 'published')::int as pub from editorial.stories`;
    console.log(`[preparação] conta de direcção: ${hit ? `pronta (${hit.role})` : "EM FALTA"}; peças: ${n.total}, publicadas: ${n.pub}.`);
  } finally {
    await c.end();
  }
}
