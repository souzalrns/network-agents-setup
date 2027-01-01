import { plainText } from "@/lib/markdown";
import { latest, site } from "@/lib/public";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export async function GET() {
  const { ctx, pub, baseUrl } = await site();
  const items = await latest(ctx, { limit: 30 });
  // XML, não HTML: todos os valores passam por esc()
  const tag = (name: string, value: string) => ["<", name, ">", esc(value), "</", name, ">"].join("");
  const entries = items.map((s) => {
    const url = `${baseUrl}/artigo/${s.slug}`;
    return "<item>" + [
      tag("title", s.title), tag("link", url), tag("guid", url), tag("pubDate", new Date(s.published_at).toUTCString()),
      s.author_name ? tag("author", s.author_name) : "", s.section_name ? tag("category", s.section_name) : "",
      tag("description", s.summary || s.subtitle || plainText(s.body).slice(0, 280)),
    ].join("") + "</item>";
  }).join("\n");
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<title>${esc(pub.name)}</title><link>${esc(baseUrl)}/</link><description>${esc(pub.description || pub.tagline)}</description><language>${esc(pub.language)}</language>
${entries}
</channel></rss>`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8", "Cache-Control": "public, max-age=300" } });
}
