"use client";
import { useEffect, useState } from "react";

type InstallEvent = Event & { prompt(): Promise<unknown> };
let pending: InstallEvent | null = null; // o navegador só oferece uma vez por carregamento
const READY = "redacao:instalar";

/** Regista o service worker, guarda o convite de instalação e avisa quando não há ligação. */
export function RedacaoPwa() {
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const update = () => setOffline(!navigator.onLine);
    const offer = (e: Event) => { e.preventDefault(); pending = e as InstallEvent; window.dispatchEvent(new Event(READY)); };
    const done = () => { pending = null; window.dispatchEvent(new Event(READY)); };
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    window.addEventListener("beforeinstallprompt", offer);
    window.addEventListener("appinstalled", done);
    // sem suporte, a redacção continua a funcionar no navegador
    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/redacao/sw.js", { scope: "/redacao", updateViaCache: "none" }).catch(() => {});
    }
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
      window.removeEventListener("beforeinstallprompt", offer);
      window.removeEventListener("appinstalled", done);
    };
  }, []);
  return offline ? <div role="status" className="offline-bar">Sem ligação à internet. Para guardar, aprovar ou publicar, espera que a ligação volte.</div> : null;
}

/** Cartão para instalar: botão quando o navegador o permite; no iPhone, as instruções. Some quando já está instalada. */
export function InstallCard() {
  const [state, setState] = useState<"hidden" | "button" | "ios">("hidden");
  useEffect(() => {
    if (window.matchMedia("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone) return;
    const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const update = () => setState(pending ? "button" : ios ? "ios" : "hidden");
    update();
    window.addEventListener(READY, update);
    return () => window.removeEventListener(READY, update);
  }, []);
  if (state === "hidden") return null;
  return (
    <section className="card install-card" aria-label="Instalar a redação">
      <div><b>Ter a redação no telemóvel</b>
        <p className="muted">{state === "ios"
          ? "No Safari, toca em Partilhar e depois em «Adicionar ao ecrã principal»."
          : "Fica com um ícone próprio e abre em ecrã inteiro."}</p>
      </div>
      {state === "button" && <button type="button" className="btn accent" onClick={async () => { const e = pending; pending = null; setState("hidden"); await e?.prompt(); }}>Instalar</button>}
    </section>
  );
}
