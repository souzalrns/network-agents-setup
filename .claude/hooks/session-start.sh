#!/bin/bash
# H-004: arranque automático do Graphify em cada sessão (hook SessionStart).
# O Graphify vive fora do repositório (~/.local), por isso não sobrevive a um ambiente novo:
# reinstala-se (barato) e gera-se o mapa. Nunca bloqueia a sessão: se falhar, avisa e segue.
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

export PATH="$HOME/.local/bin:$PATH"
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$CLAUDE_ENV_FILE"
fi

# [mcp] extra: necessário para o servidor graphify-mcp declarado em .mcp.json.
if ! command -v graphify-mcp >/dev/null 2>&1; then
  if command -v uv >/dev/null 2>&1; then
    uv tool install "graphifyy[mcp]" --quiet || { echo "aviso: não consegui instalar o graphify" >&2; exit 0; }
  else
    echo "aviso: uv não encontrado; graphify não instalado" >&2
    exit 0
  fi
fi

# graphify-out/ é gitignored: extração completa se faltar, atualização incremental caso contrário (AST, sem rede nem custo).
if [ -f graphify-out/graph.json ]; then
  graphify update . || echo "aviso: graphify update falhou; o mapa pode estar desatualizado" >&2
else
  graphify update . || echo "aviso: não consegui gerar o mapa do graphify" >&2
fi
exit 0
