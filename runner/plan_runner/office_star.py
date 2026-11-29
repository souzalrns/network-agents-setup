"""Escritório animado (OFFICE-STAR-1): os agentes do escritório como personagens no Star-Office-UI.

Não desenhamos nada: o Star-Office-UI (ringhyacinth/Star-Office-UI; código MIT, imagens só para uso não comercial)
já anima personagens por estado. Esta ponte só lhe diz o que cada agente está a fazer, lendo o MESMO snapshot que
a página 2D (`plan_runner.office`). O motor não espera por ela nem depende dela.

Estados (os 6 do escritório -> os do Star-Office-UI):
    working -> executing    thinking -> researching    needs -> syncing (à espera de um humano)
    idle    -> idle         error    -> error          untracked -> NÃO se envia

`untracked` (agentes só do MCP de produção, ainda sem telemetria) nunca é enviado: o Star-Office-UI não tem
"desconhecido", e mostrá-los parados seria fingir que sabemos. Ficam visíveis na página 2D, que é a vista completa.

Protocolo (já usado pelo economia-trader): `POST /join-agent {name,state,detail,joinKey}` uma vez por agente
-> `agentId`; depois `POST /agent-push {agentId,joinKey,state,detail}` só quando o estado muda.

Uso (a chave vem do ambiente, nunca da linha de comandos nem do estado em disco):
    export STAR_OFFICE_URL=http://127.0.0.1:19000 STAR_OFFICE_JOIN_KEY=...
    cd runner && python -m plan_runner.office_star [--active-only] [--watch SEGUNDOS] [--state ficheiro.json] RUN_DIR...

Licença: as imagens do Star-Office-UI são só para uso não comercial. Para outro uso, trocar as imagens.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

STAR_STATE = {"working": "executing", "thinking": "researching", "needs": "syncing", "idle": "idle", "error": "error"}
Post = Callable[[str, dict[str, Any]], dict[str, Any]]
DEFAULT_STATE_FILE = ".office-star-state.json"


def http_post(url: str, body: dict[str, Any]) -> dict[str, Any]:
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"esquema de URL recusado: {url.split(':', 1)[0]}")
    r = httpx.post(url, json=body, timeout=5.0)
    r.raise_for_status()
    return r.json() if r.content else {}


def agents_of(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    """Lista plana de agentes do snapshot, com o departamento e o lugar."""
    out = []
    for dept in snapshot.get("departments") or []:
        for seat in dept.get("seats") or []:
            for a in seat.get("agents") or []:
                out.append({**a, "dept": dept["name"], "seat": seat["name"]})
    return out


def label(agent: dict[str, Any]) -> str:
    """Nome curto (o ecrã é pequeno) com «IA» (AI Act, art. 50); a função e o «agente IA» completo vão no detalhe."""
    short = agent["id"].split(".")[-1].removeprefix("mcp:")
    return f"{short} · IA"[:28]


def detail(agent: dict[str, Any]) -> str:
    step = f" · passo {agent['step_id']}" if agent.get("step_id") else ""
    return f"{agent['seat']} ({agent['dept']}) · agente IA{step}"[:120]


class StarBridge:
    def __init__(self, url: str, join_key: str, state_path: str | Path, post: Post = http_post) -> None:
        if not join_key:
            raise ValueError("falta a chave de entrada (STAR_OFFICE_JOIN_KEY)")
        self.url = url.rstrip("/")
        self.join_key = join_key
        self.state_path = Path(state_path)
        self.post = post
        st = json.loads(self.state_path.read_text(encoding="utf-8")) if self.state_path.exists() else {}
        self.agent_ids: dict[str, str] = st.get("agent_ids", {})
        self.last: dict[str, str] = st.get("last", {})
        self.last_at: dict[str, float] = st.get("last_at", {})

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps({"agent_ids": self.agent_ids, "last": self.last, "last_at": self.last_at}), encoding="utf-8")
        self.state_path.chmod(0o600)

    def _join(self, agent: dict[str, Any], star: str) -> str:
        res = self.post(f"{self.url}/join-agent", {"name": label(agent), "state": star, "detail": detail(agent), "joinKey": self.join_key})
        if not res.get("ok") or not res.get("agentId"):
            raise RuntimeError(f"entrada recusada para {agent['id']}: {res.get('msg')}")
        self.agent_ids[agent["id"]] = str(res["agentId"])
        return self.agent_ids[agent["id"]]

    def sync(self, snapshot: dict[str, Any], *, active_only: bool = False, heartbeat: float = 120.0,
             now: Callable[[], float] = time.time) -> dict[str, Any]:
        """Envia o que mudou, mais um sinal de vida a cada `heartbeat` s (o Star-Office-UI dá como offline quem
        não envia nada em 5 min). Um agente com erro de envio não pára os outros."""
        report: dict[str, Any] = {"joined": 0, "pushed": 0, "unchanged": 0, "untracked_skipped": 0, "errors": []}
        for a in agents_of(snapshot):
            star = STAR_STATE.get(a["state"])
            if star is None:
                report["untracked_skipped"] += 1
                continue
            if active_only and star == "idle" and a["id"] not in self.agent_ids:
                continue
            try:
                if a["id"] not in self.agent_ids:
                    self._join(a, star)
                    report["joined"] += 1
                    self.last[a["id"]], self.last_at[a["id"]] = star, now()
                    continue
                if self.last.get(a["id"]) == star and now() - self.last_at.get(a["id"], 0) < heartbeat:
                    report["unchanged"] += 1
                    continue
                try:
                    self.post(f"{self.url}/agent-push", {"agentId": self.agent_ids[a["id"]], "joinKey": self.join_key,
                                                         "state": star, "detail": detail(a)})
                except httpx.HTTPStatusError as e:
                    if e.response.status_code != 404:   # o servidor perdeu o agente (reinício): entra de novo
                        raise
                    self._join(a, star)
                    report["joined"] += 1
                else:
                    report["pushed"] += 1
                self.last[a["id"]], self.last_at[a["id"]] = star, now()
            except (httpx.HTTPError, RuntimeError, ValueError) as e:
                report["errors"].append(f"{a['id']}: {type(e).__name__}")  # nunca a chave nem o corpo do pedido
        self._save()
        return report


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    active_only = "--active-only" in args
    args = [a for a in args if a != "--active-only"]
    watch = 0.0
    if "--watch" in args:
        i = args.index("--watch")
        watch, args = float(args[i + 1]), args[:i] + args[i + 2:]
    state = DEFAULT_STATE_FILE
    if "--state" in args:
        i = args.index("--state")
        state, args = args[i + 1], args[:i] + args[i + 2:]
    url, key = os.environ.get("STAR_OFFICE_URL", "").strip(), os.environ.get("STAR_OFFICE_JOIN_KEY", "").strip()
    if not url or not key:
        print("faltam STAR_OFFICE_URL e STAR_OFFICE_JOIN_KEY no ambiente", file=sys.stderr)
        return 2
    from .office import snapshot, validate_office

    root = Path(__file__).resolve().parents[2]
    errors = validate_office(root)
    if errors:
        print("config/office.yaml inválido: " + "; ".join(errors[:3]), file=sys.stderr)
        return 1
    bridge = StarBridge(url, key, state)
    while True:
        rep = bridge.sync(snapshot(root, [Path(p) for p in args]), active_only=active_only)
        print(f"Star-Office-UI: {rep['joined']} entraram, {rep['pushed']} actualizados, {rep['unchanged']} sem mudança, "
              f"{rep['untracked_skipped']} sem telemetria (não enviados), {len(rep['errors'])} erros", flush=True)
        for e in rep["errors"][:5]:
            print(f"  - {e}", file=sys.stderr)
        if not watch:
            break
        threading.Event().wait(watch)   # pausa entre ciclos do --watch
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
