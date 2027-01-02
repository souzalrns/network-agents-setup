import { cookies } from "next/headers";
import type { NextRequest } from "next/server";
import { SESSION_COOKIE } from "@/lib/auth";
import { loginFromCommand } from "@/lib/auth-core";
import { landing, ticketIsValid } from "@/lib/command";

const go = (path: string) => new Response(null, {
  status: 303, headers: { Location: path, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" },
});
const fail = (msg: string) => go(`/redacao/entrar?erro=${encodeURIComponent(msg)}`);

export async function GET(req: NextRequest) {
  const q = req.nextUrl.searchParams;
  const email = process.env.EDITORIAL_ADMIN_EMAIL, slug = process.env.EDITORIAL_DEFAULT_PUBLICATION;
  if (!email || !slug || !(await ticketIsValid(q.get("bilhete") ?? ""))) {
    return fail("A entrada pelo Command expirou. Volta ao Command e toca outra vez no botão.");
  }
  const r = await loginFromCommand(email, slug);
  if (!r.ok) return fail("A conta de direção não tem acesso a esta publicação.");
  (await cookies()).set(SESSION_COOKIE, r.token, {
    httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", expires: r.expires,
  });
  return go(landing(q.get("para")));
}
