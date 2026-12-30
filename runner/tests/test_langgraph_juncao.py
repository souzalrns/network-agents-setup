"""Um passo com várias dependências só arranca quando TODAS acabam (motor LangGraph).

Uma aresta por dependência significa «basta uma»: o gate final era pedido enquanto a conformidade
ainda corria, e a impressão digital da aprovação (M-009) saía sem ela ou com o ficheiro a meio.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
import yaml

from tests.politica import politica_dict

pytest.importorskip("langgraph")
from plan_runner import langgraph_engine as le  # noqa: E402

GATE = {"level": "step", "kind": "output_review", "allow": ["approve", "reject"]}


def _passo(id_: str, deps: list[str], n: int) -> dict:
    return {"id": id_, "action": "copy_social", "depends_on": deps, "output_artifact": f"artifacts/0{n}-{id_}.md"}


def _corre(tmp_path: Path, out: Path, monkeypatch, primeiro_gate: bool) -> list[dict]:
    steps = [{"id": "inicio", "action": "plan_approve", "depends_on": [], "human_gate": GATE}] if primeiro_gate else []
    steps += [_passo("texto", ["inicio"] if primeiro_gate else [], 1), _passo("conformidade", ["texto"], 2),
              {"id": "final", "action": "plan_approve", "depends_on": ["texto", "conformidade"], "human_gate": GATE}]
    plano = tmp_path / "plan.yaml"
    plano.write_text(yaml.safe_dump(politica_dict({"id": "juncao", "objective": "x", "steps": steps})), encoding="utf-8")
    original = le.execute_stub

    def lento(out, step):
        if step.id == "conformidade":
            time.sleep(0.3)
        return original(out, step)

    monkeypatch.setattr(le, "execute_stub", lento)
    le.run_plan_langgraph(plano, mode="stub", out_dir=out)
    if primeiro_gate:
        le.resume_plan_langgraph(out, "approve")
    return [json.loads(x) for x in (out / "events.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("primeiro_gate", [False, True], ids=["run", "resume"])
def test_gate_so_e_pedido_depois_de_todas_as_dependencias(tmp_path, tmp_run_dir, monkeypatch, primeiro_gate):
    eventos = _corre(tmp_path, tmp_run_dir, monkeypatch, primeiro_gate)
    ordem = [(e["type"], (e.get("payload") or {}).get("step_id")) for e in eventos]
    pedido = ordem.index(("human_gate_requested", "final"))
    assert ordem.index(("step_finished", "conformidade")) < pedido
    impressao = eventos[pedido]["payload"]["fingerprint"]["artifacts"]
    assert "artifacts/02-conformidade.md" in impressao
