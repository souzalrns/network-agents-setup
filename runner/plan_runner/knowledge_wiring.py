"""S9 -- liga o L5 (retrieve_knowledge/McpKnowledge) a execucao real de planos.

Design: docs/architecture/memory/FASE4-SINTESE.md secao "Fase 0 -- agora".
Achado que motivou isto: docs/architecture/memory/FASE1-MEMORIA.md confirmou,
por leitura directa do codigo, que retrieve_knowledge/McpKnowledge nunca eram
chamados por engine.py/langgraph_engine.py/cli.py/executor.py -- o RAG (L5)
existia mas estava desligado da execucao.

Este modulo e ADITIVO:
    - NAO toca em executor.py (execute_stub/execute_external_request
      continuam com o mesmo contrato, a mesma StepResult, o mesmo request.json).
    - NAO toca em models.py (le step.raw, que ja guarda o dict original do
      YAML, sem precisar de um campo novo em Step).
    - Escreve um ficheiro NOVO, `pending_steps/<step_id>/knowledge_context.md`,
      ao lado do que execute_external_request ja escreve nesse mesmo
      directorio -- nunca dentro de request.json, nunca substitui nada.
    - Opt-in por step: so corre se o step tiver um bloco `knowledge:` no
      plan.yaml. Planos existentes sem esse bloco ficam 100% inalterados.

Formato do bloco opcional no plan.yaml:

    steps:
      - id: research
        action: research
        knowledge:
          kb: marketing
          query: "..."       # obrigatorio
          top_k: 8            # opcional, default do proprio retrieve_knowledge
          require_citations: false   # opcional, default do proprio retrieve_knowledge

Falha de retrieval (rede, quota Gemini excedida, MCP_API_KEY em falta, etc.)
fica registada no events.jsonl e num ficheiro de contexto com o motivo. Num
passo que EXIGE o contexto (R6 de config/plan-policy.yaml) o executor recusa
depois correr o passo sem ele (M-009, `executor.knowledge_gap`); nos outros
passos o worker segue, sabendo que o contexto nao chegou.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .artifact_sources import KNOWLEDGE_SOURCES_FILE, knowledge_sources
from .events import EventLog
from .knowledge import grounding_block, retrieve_knowledge
from .mcp_knowledge import McpKnowledge, McpKnowledgeError
from .models import Step

CONTEXT_FILENAME = "knowledge_context.md"


def _context_path(out_root: Path, step: Step) -> Path:
    return out_root / "pending_steps" / step.id / CONTEXT_FILENAME


def inject_knowledge_context(
    out_root: Path,
    step: Step,
    log: EventLog,
    run_id: str,
) -> None:
    """Se o step pedir conhecimento (bloco `knowledge:` no plan.yaml), busca-o
    no L5 e escreve-o ao lado dos outros ficheiros do step. No-op silencioso
    se o step nao pedir nada -- e o caso de todos os planos existentes hoje.
    """
    spec = step.raw.get("knowledge") if isinstance(step.raw, dict) else None
    if not spec or not isinstance(spec, dict):
        return

    kb = spec.get("kb")
    query = spec.get("query")
    if not kb or not query:
        log.append(
            "knowledge_context_skipped",
            run_id,
            {"step_id": step.id, "reason": "knowledge block missing kb or query"},
        )
        return

    top_k = spec.get("top_k")
    require_citations = spec.get("require_citations")
    filters = spec.get("filters")

    if os.environ.get("PLAN_RUNNER_KB_BACKEND", "").strip().lower() == "local":
        from .local_knowledge import (
            LocalKnowledge,  # sem rede: ficheiros reais com citação (R6 mantém-se)
        )

        backend: Any = LocalKnowledge.from_env()
    else:
        backend = McpKnowledge()
    kwargs: dict[str, Any] = {"backend": backend}
    if top_k is not None:
        kwargs["top_k"] = int(top_k)
    if require_citations is not None:
        kwargs["require_citations"] = bool(require_citations)
    if filters is not None:
        kwargs["filters"] = filters

    path = _context_path(out_root, step)
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        hits = retrieve_knowledge(kb, query, **kwargs)
    except McpKnowledgeError as e:
        # Falha conhecida (429 Gemini, rede, MCP_API_KEY em falta, etc.) --
        # nao aborta o step. Ver RATE-LIMITS.md para o achado da quota.
        path.write_text(
            "[L5 CONTEXT: FALHA]\n"
            f"Nao foi possivel obter contexto de '{kb}' -- {e}\n"
            "Nao inventar dados que substituam o que faltou. Num passo que "
            "exige este contexto (config/plan-policy.yaml, R6) o motor nao "
            "chega a chamar o worker (M-009).\n"
            "[/L5 CONTEXT]\n",
            encoding="utf-8",
        )
        log.append(
            "knowledge_context_failed",
            run_id,
            {"step_id": step.id, "kb": kb, "error": str(e)[:300]},
        )
        return
    except Exception as e:  # noqa: BLE001 -- enriquecimento opcional, nunca derruba o step
        path.write_text(
            "[L5 CONTEXT: FALHA]\n"
            f"Erro inesperado ao obter contexto de '{kb}': {e}\n"
            "[/L5 CONTEXT]\n",
            encoding="utf-8",
        )
        log.append(
            "knowledge_context_failed",
            run_id,
            {"step_id": step.id, "kb": kb, "error": f"{type(e).__name__}: {e}"[:300]},
        )
        return

    path.write_text(grounding_block(hits), encoding="utf-8")
    # F3-ART-1: as fontes do contexto vão para o result.json do passo (artifact_sources.collect)
    (path.parent / KNOWLEDGE_SOURCES_FILE).write_text(
        json.dumps(knowledge_sources(hits, kb), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log.append(
        "knowledge_context_injected",
        run_id,
        {"step_id": step.id, "kb": kb, "hit_count": len(hits)},
    )
