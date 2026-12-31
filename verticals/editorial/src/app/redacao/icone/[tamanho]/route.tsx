import { ImageResponse } from "next/og";
import { site } from "@/lib/public";

const SIZES: Record<string, { px: number; mark: number }> = {
  "180": { px: 180, mark: 0.7 },
  "192": { px: 192, mark: 0.7 },
  "512": { px: 512, mark: 0.7 },
  // «maskable»: o sistema recorta até 20% de cada lado, por isso a marca é mais pequena
  "512-recorte": { px: 512, mark: 0.52 },
};

/** Ícone desenhado a partir da marca: inicial do nome sobre a cor de destaque, inclinada como no cabeçalho. */
export async function GET(_req: Request, { params }: { params: Promise<{ tamanho: string }> }) {
  const size = SIZES[(await params).tamanho];
  if (!size) return new Response("Não encontrado", { status: 404 });
  const { pub } = await site();
  const words = pub.name.split(/\s+/).filter(Boolean);
  // artigos iniciais («O Bode», «A Gazeta») não identificam a marca
  const word = words.length > 1 && /^(o|a|os|as|the)$/i.test(words[0]!) ? words[1]! : words[0] ?? "R";
  const box = Math.round(size.px * size.mark);
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: pub.primary_color }}>
      <div style={{ width: box, height: box, display: "flex", alignItems: "center", justifyContent: "center", borderRadius: box * 0.18,
        background: pub.secondary_color, color: pub.primary_color, fontSize: box * 0.78, lineHeight: 1, transform: "rotate(-4deg)",
        WebkitTextStroke: `${box * 0.03}px ${pub.primary_color}` }}>
        {[...word][0]!.toUpperCase()}
      </div>
    </div>,
    { width: size.px, height: size.px },
  );
}
