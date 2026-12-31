import type { Metadata, Viewport } from "next";
import { RedacaoPwa } from "@/components/pwa";
import { site } from "@/lib/public";

export async function generateMetadata(): Promise<Metadata> {
  const { pub } = await site();
  return {
    manifest: "/redacao/manifest.webmanifest",
    appleWebApp: { capable: true, title: pub.name, statusBarStyle: "default" },
    icons: { icon: pub.favicon_url || "/redacao/icone/192", apple: { url: "/redacao/icone/180", sizes: "180x180", type: "image/png" } },
  };
}

export async function generateViewport(): Promise<Viewport> {
  const { pub } = await site();
  return { width: "device-width", initialScale: 1, themeColor: pub.primary_color };
}

export default function RedacaoLayout({ children }: { children: React.ReactNode }) {
  return <><RedacaoPwa />{children}</>;
}
