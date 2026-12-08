"""OFFICE-STAR-1: ponte do escritório para o Star-Office-UI (servidor falso, sem rede)."""
from __future__ import annotations

import json
import stat

import httpx
import pytest

from plan_runner import office_star as os_


def _snap(*agents):
    return {"departments": [{"name": "Marketing", "seats": [{"name": "COPY", "agents": [
        {"id": i, "state": s, "step_id": st} for i, s, st in agents]}]}]}


class Fake:
    def __init__(self):
        self.calls = []
        self.fail_for = set()

    def __call__(self, url, body):
        self.calls.append((url.rsplit("/", 1)[1], body))
        if body.get("name") and any(f in body["name"] for f in self.fail_for):
            raise httpx.ConnectError("x")
        return {"ok": True, "agentId": f"id-{len(self.calls)}"} if url.endswith("join-agent") else {"ok": True}


def test_estados_traduzidos_e_untracked_nunca_enviado(tmp_path):
    f = Fake()
    snap = _snap(("a.w", "working", "s1"), ("a.t", "thinking", None), ("a.n", "needs", None), ("a.i", "idle", None),
                 ("a.e", "error", None), ("mcp:x", "untracked", None))
    rep = os_.StarBridge("http://h", "k", tmp_path / "s.json", f).sync(snap)
    assert [c[1]["state"] for c in f.calls] == ["executing", "researching", "syncing", "idle", "error"]
    assert rep["joined"] == 5 and rep["untracked_skipped"] == 1 and rep["errors"] == []
    assert all(c[1]["name"].endswith("· IA") and "agente IA" in c[1]["detail"] for c in f.calls)   # AI Act, art. 50


def test_entra_uma_vez_e_so_envia_quando_muda(tmp_path):
    f = Fake()
    b = os_.StarBridge("http://h", "k", tmp_path / "s.json", f)
    b.sync(_snap(("a.w", "idle", None)))
    assert b.sync(_snap(("a.w", "idle", None)))["unchanged"] == 1
    assert b.sync(_snap(("a.w", "working", "s1")))["pushed"] == 1
    assert [c[0] for c in f.calls] == ["join-agent", "agent-push"]
    b2 = os_.StarBridge("http://h", "k", tmp_path / "s.json", f)      # novo processo: lembra-se
    assert b2.sync(_snap(("a.w", "working", "s1")))["unchanged"] == 1


def test_active_only_ignora_idle_que_ainda_nao_entrou(tmp_path):
    f = Fake()
    rep = os_.StarBridge("http://h", "k", tmp_path / "s.json", f).sync(_snap(("a.i", "idle", None), ("a.w", "working", None)), active_only=True)
    assert rep["joined"] == 1 and len(f.calls) == 1


def test_um_agente_com_erro_nao_para_os_outros_e_a_chave_nao_vaza(tmp_path):
    f = Fake()
    f.fail_for = {"a1 ·"}
    rep = os_.StarBridge("http://h", "SEGREDO123", tmp_path / "s.json", f).sync(_snap(("a.a1", "working", None), ("a.a2", "working", None)))
    assert rep["joined"] == 1 and len(rep["errors"]) == 1
    assert "SEGREDO123" not in json.dumps(rep) and "SEGREDO123" not in (tmp_path / "s.json").read_text()


def test_estado_em_disco_so_o_dono_le(tmp_path):
    os_.StarBridge("http://h", "k", tmp_path / "s.json", Fake()).sync(_snap(("a.w", "idle", None)))
    assert stat.S_IMODE((tmp_path / "s.json").stat().st_mode) == 0o600


def test_recusa_esquema_estranho_e_chave_vazia(tmp_path):
    with pytest.raises(ValueError, match="esquema"):
        os_.http_post("file:///etc/passwd", {})
    with pytest.raises(ValueError, match="chave"):
        os_.StarBridge("http://h", "", tmp_path / "s.json")


def test_snapshot_real_do_repo_converte_sem_erro(tmp_path):
    from pathlib import Path

    from plan_runner.office import snapshot
    f = Fake()
    rep = os_.StarBridge("http://h", "k", tmp_path / "s.json", f).sync(snapshot(Path(__file__).resolve().parents[2], []))
    assert rep["joined"] == 90 and rep["untracked_skipped"] == 21 and rep["errors"] == []   # 111 = 90 do runner + 21 só do MCP


def test_sinal_de_vida_reenvia_o_que_nao_mudou_depois_do_intervalo(tmp_path):
    f, t = Fake(), [1000.0]
    b = os_.StarBridge("http://h", "k", tmp_path / "s.json", f)
    snap = _snap(("a.w", "idle", None))
    b.sync(snap, now=lambda: t[0])
    t[0] += 60
    assert b.sync(snap, now=lambda: t[0])["unchanged"] == 1          # ainda dentro dos 120 s
    t[0] += 100
    assert b.sync(snap, now=lambda: t[0])["pushed"] == 1             # passou o intervalo: sinal de vida
    assert [c[0] for c in f.calls] == ["join-agent", "agent-push"]


def test_servidor_que_perdeu_o_agente_faz_entrar_de_novo(tmp_path):
    class Lost(Fake):
        def __call__(self, url, body):
            if url.endswith("agent-push"):
                raise httpx.HTTPStatusError("x", request=httpx.Request("POST", url), response=httpx.Response(404))
            return super().__call__(url, body)
    f = Lost()
    b = os_.StarBridge("http://h", "k", tmp_path / "s.json", f)
    b.sync(_snap(("a.w", "idle", None)))
    rep = b.sync(_snap(("a.w", "working", None)))
    assert rep["joined"] == 1 and rep["errors"] == []
