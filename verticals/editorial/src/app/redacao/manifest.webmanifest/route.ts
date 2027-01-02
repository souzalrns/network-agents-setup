import { site } from "@/lib/public";

/** Manifesto da redacção instalável. Nome e cores vêm da configuração da publicação. */
export async function GET() {
  const { pub } = await site();
  const icon = (size: string, purpose: string) => ({
    src: `/redacao/icone/${size}`, sizes: size.startsWith("192") ? "192x192" : "512x512", type: "image/png", purpose,
  });
  return Response.json({
    id: "/redacao",
    name: `${pub.name} · Redação`,
    short_name: pub.name,
    description: `Redação de ${pub.name}: pautas, peças, revisão e aprovação`,
    lang: pub.language,
    start_url: "/redacao",
    scope: "/redacao",
    display: "standalone",
    background_color: pub.primary_color,
    theme_color: pub.primary_color,
    icons: [icon("192", "any"), icon("512", "any"), icon("512-recorte", "maskable")],
  }, { headers: { "Content-Type": "application/manifest+json; charset=utf-8" } });
}
