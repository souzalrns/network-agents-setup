"""LocalKnowledge: backend L5 sem rede, lido de ficheiros reais (texto/markdown) do disco.

Para quê: o R6 do runner exige contexto da base de conhecimento com fontes citadas e falha fechado quando o
agent-network-mcp não está acessível (MCP_API_KEY ausente). Este backend dá a mesma garantia com ficheiros que
existem: cada hit é um excerto real, com o ficheiro e as linhas como citação. Nada é inventado: sem excerto
que case com a pergunta, devolve [] e o R6 continua a falhar.

Ligação: PLAN_RUNNER_KB_BACKEND=local e PLAN_RUNNER_KB_LOCAL="<pasta>=<autoridade>;<pasta>=<autoridade>"
(autoridade: oficial | curado | experimental; omissão = curado). Pesquisa por radicais de 6 letras, sem
acentos. Não usa LLM, nem rede, nem dependências novas.
"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Any

EXTS = {".md", ".txt"}
CHUNK_LINES = 18
AUTHORITIES = {"oficial", "curado", "experimental"}
STOP = {"para", "como", "qual", "quais", "sobre", "entre", "pelo", "pela", "dos", "das", "uma", "uns", "que", "com", "sem"}


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _terms(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z0-9]{3,}", _norm(text)) if w not in STOP}


class LocalKnowledge:
    def __init__(self, roots: list[tuple[Path, str]]):
        self.roots = [(Path(p), a if a in AUTHORITIES else "curado") for p, a in roots]

    @classmethod
    def from_env(cls) -> "LocalKnowledge":
        raw = os.environ.get("PLAN_RUNNER_KB_LOCAL", "").strip()
        roots: list[tuple[Path, str]] = []
        for part in filter(None, (p.strip() for p in raw.split(";"))):
            path, _, auth = part.partition("=")
            roots.append((Path(path.strip()), auth.strip() or "curado"))
        return cls(roots)

    def _files(self):
        for root, auth in self.roots:
            files = [root] if root.is_file() else sorted(root.rglob("*")) if root.is_dir() else []
            for f in files:
                if f.is_file() and f.suffix.lower() in EXTS:
                    yield f, auth

    def retrieve(
        self,
        kb: str,
        query: str,
        *,
        top_k: int,
        filters: dict[str, Any] | None,
        require_citations: bool,
    ) -> list[dict[str, Any]]:
        _ = (kb, filters, require_citations)
        q = _terms(query)
        if not q:
            return []
        scored: list[tuple[float, dict[str, Any]]] = []
        for f, auth in self._files():
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for i in range(0, len(lines), CHUNK_LINES):
                block = lines[i : i + CHUNK_LINES]
                text = "\n".join(block).strip()
                if len(text) < 40:
                    continue
                hit_terms = q & _terms(text)
                if len(hit_terms) < max(2, len(q) // 3):
                    continue
                scored.append(
                    (
                        len(hit_terms) / len(q),
                        {
                            "content": text,
                            "citation": {"source": f.name, "locator": f"linhas {i + 1}-{i + len(block)}", "uri": f"file://{f.resolve()}"},
                            "metadata": {"authority": auth, "document_type": "ficheiro_local", "backend": "local"},
                        },
                    )
                )
        scored.sort(key=lambda x: -x[0])
        return [h for _, h in scored[:top_k]]
