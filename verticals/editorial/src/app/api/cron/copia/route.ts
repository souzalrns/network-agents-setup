import { backupConfigured, backupPublication } from "@/lib/backup-auto";
import { cronAuthorized } from "@/lib/cron";

export const maxDuration = 300;

/** Cópia de segurança diária da publicação, para o armazenamento privado. */
export async function POST(req: Request) {
  if (!cronAuthorized(req)) return Response.json({ error: "não autorizado" }, { status: 401 });
  const email = process.env.EDITORIAL_ADMIN_EMAIL, slug = process.env.EDITORIAL_DEFAULT_PUBLICATION;
  if (!email || !slug || !backupConfigured()) return Response.json({ error: "cópia automática por configurar" }, { status: 503 });
  try {
    const r = await backupPublication(email, slug);
    console.log(`[cópia] ${r.path}: ${r.bytes} bytes, ${r.stories} peças, ${r.images} imagens novas, lida de volta e igual`);
    return Response.json(r);
  } catch (e) {
    console.error("[cópia] falhou:", (e as Error).message);
    return Response.json({ error: "a cópia falhou" }, { status: 500 });
  }
}
export const GET = POST;
