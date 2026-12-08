# Escritório dos Agentes — contrato (OFFICE-A1)

> Decisões do maestro (2026-10-24): **opção A**, o escritório é uma **projecção de eventos reais**;
> **D1 = A**, os departamentos são do escritório e não as áreas do router.
> Não guarda estado próprio, não anima trabalho que não existe e não esconde nenhum agente.
> O motor (planos, router, HITL, memória) não muda: o escritório só o lê.

**Hoje:** 111 agentes (90 do runner + 21 só do MCP de produção), 18 departamentos em 2 alas, 47 lugares. Números gerados em [`docs/generated/INVENTORY.md`](../generated/INVENTORY.md); o teste `test_inventory.py` falha se esta linha divergir. O Comercial ganhou LEADS INBOUND, PROPOSTAS e FOLLOW-UPS com o COM-1 (`docs/ops/COMERCIAL.md`). Com o M-006, os lugares do Marketing passaram a seguir as áreas da agência e o Comercial ganhou CAPTAÇÃO & RELAÇÃO; 11 agentes passaram a modos de um herdeiro (P-89 = A); a fase 2 juntou 9 agentes de execução e a verificação de compliance em todas as áreas ([`ESTRUTURA-AREAS.md`](../orchestration/marketing/ESTRUTURA-AREAS.md)).

## 1. Peças

| Peça | Onde | O que faz |
|---|---|---|
| Mapa de lugares | `config/office.yaml` | 2 alas (funções, negócios) → departamentos → lugares → agentes reais |
| Inventário do MCP | `config/mcp-agents.yaml` | Os 34 agentes de `agent-network-mcp/lib/agents.js`; `runtime:` liga os 13 que também existem no runner |
| Validação | `python -m plan_runner.office` (CI: `runner-tests.yml`) | Falha se o mapa puder mentir (§2) |
| Projecção | `plan_runner/office.py → project()` | `events.jsonl` dos runs → estado por agente, lugar e departamento |
| Snapshot | `python -m plan_runner.office --project RUN_DIR...` | JSON que a UI lê (§5) |
| Testes | `runner/tests/test_office.py` | Validação, cada evento, agregação e 1 run real em stub |

## 2. Regras do mapa

- **Os departamentos não são as áreas do router (D1 = A).** O router continua a escolher pela área; o escritório agrupa para pessoas lerem. Mudar um lugar não mexe no routing nem no conector do Claude.ai.
- Duas alas: `funcoes` (Direção, Marketing, Comercial, Atendimento, Finanças, Jurídico & Compliance, Software, Segurança, Pesquisa, Trading, Jogos, Documentação) e `negocios` (Construção & Técnica, ViannaLegal, Imobiliário, Produto Digital, Formação & SST, Saúde).
- Cada agente do runner (`areas[].agents[]`) está em **exactamente um** lugar: sem órfãos, sem duplicados, sem inventados.
- Cada agente **só do MCP** (`runtime: null` em `config/mcp-agents.yaml`) está em exactamente um lugar, escrito `mcp:<id>`. Os 13 que existem nos dois sítios entram pelo id do runner, uma vez só (o snapshot diz `"mcp": "<id>"`).
- `lead`: `null` ou um agente do próprio departamento. Só é Lead quem orquestra de facto 
  - **P-90 (M-006):** um **lugar** também pode ter `lead` (um agente desse lugar). Um lead com skill, de lugar ou de departamento, só é aceite se houver evidência num plano do runner (`docs/orchestration/**/*.plan.yaml`): um passo de outro agente do mesmo lugar (ou departamento) depende, directa ou indirectamente, do passo do lead (`office.orchestration_evidence`). Hoje: os 7 líderes de área do Marketing (lugares) e o `marketing.lider_crm` (departamento Comercial), provados pelos templates em `docs/orchestration/marketing/templates/areas/`. O `marketing.marketing` (sem skill, dispatch pelo router) mantém a regra antiga.
- Departamentos sem agentes (Jogos, Documentação) ficam com `seats: []`; a UI mostra "sem agentes ainda".
- Nomes de lugar são **funções** (PESQUISA, QUALIDADE), nunca nomes humanos: quem usa o escritório tem de saber que fala com uma IA (AI Act, art. 50). A UI mostra sempre "agente IA".

## 3. Atribuição de um passo a um agente

1. O evento `step_started` traz a `action` do passo.
2. A `action` resolve-se pelo frontmatter de `agents/**/*.agent.md` (`action:`). A validação exige que cada `action` pertença a **um só** agente.
3. `plan_approve` é um gate humano, não trabalho de um agente: não se atribui.
4. Uma `action` sem dono vai para `unattributed` no snapshot. Fica à vista, não desaparece. O teste `test_todos_os_passos_dos_planos_sao_atribuiveis_a_um_agente` garante que hoje todos os planos de `docs/orchestration/` resolvem.

## 4. Evento → estado

Ordem de gravidade (do pior para o melhor): **erro → precisa de ti → a trabalhar → a pensar → à espera → sem telemetria**.

**Sem telemetria** (`untracked`): os agentes do MCP de produção ainda não emitem eventos. Nunca aparecem "à espera" como se soubéssemos; só ganham estado real quando o MCP registar chamadas (OFFICE-A2).

| Evento do runner | Estado | Vai para |
|---|---|---|
| `step_started`, `tool_called`, `budget_resumed` | a trabalhar | agente do passo |
| `step_waiting_external` | a pensar | agente do passo |
| `step_finished`, `human_gate_resolved` | à espera | agente do passo (ou o último activo do run) |
| `step_failed` | erro | agente do passo |
| `human_gate_requested`, `tool_approval_requested`, `budget_exceeded` | precisa de ti | agente do passo; num gate `plan_approve`, o último agente activo do run (é o trabalho dele que espera decisão) |
| `plan_aborted`, `done_when_failed` | erro | último agente activo do run |
| `plan_done` | à espera | todos os agentes do run |

Agregação:
- **agente:** o estado do evento mais recente que lhe foi atribuído, em qualquer run;
- **lugar:** o mais grave dos seus agentes. Um lugar nunca parece calmo com um agente em erro;
- **departamento:** o mais grave dos seus lugares; `null` se não tiver lugares;
- `untracked` só ganha quando nenhum agente do lugar tem eventos possíveis (um lugar com um agente do runner à espera e um do MCP fica "à espera").

## 5. Snapshot

```json
{
  "version": 1,
  "generated_at": "…",
  "states": ["error", "needs", "working", "thinking", "idle", "untracked"],
  "agent_count": 100,
  "departments": [
    {"id": "marketing", "wing": "funcoes", "name": "Marketing", "lead": "marketing.marketing", "agent_count": 50, "state": "needs",
     "seats": [{"id": "marketing-qualidade", "name": "QUALIDADE", "does": "Revê tudo antes de sair", "state": "needs",
                "agents": [{"id": "marketing.critic_item13", "source": "runtime", "mcp": null, "state": "needs", "run_id": "…", "step_id": "…", "at": "…", "event": "human_gate_requested"}]}]},
    {"id": "negocio-viannalegal", "wing": "negocios", "name": "ViannaLegal", "lead": null, "agent_count": 2, "state": "untracked",
     "seats": [{"id": "viannalegal-site", "name": "CIDADANIA", "does": "…", "state": "untracked",
                "agents": [{"id": "mcp:viannalegal", "source": "mcp", "mcp": "viannalegal", "state": "untracked", "run_id": null, "step_id": null, "at": null, "event": null}]}]}
  ],
  "unattributed": []
}
```

**Privacidade:** o snapshot só leva metadados (ids, estado, hora, tipo de evento). Nunca leva o objectivo do plano, payloads, conteúdos ou nomes de clientes. Isto conta sobretudo para o Jurídico (sigilo profissional da OA e RGPD).

## 6. Escritório 2D (OFFICE-A3, v0)

```bash
cd runner
python -m plan_runner.office --html ../pilots/office/index.html --label "Ensaio em stub" ../pilots/run-*/
```

- Uma página HTML **autónoma** (`plan_runner/office_html.py`): sem servidor, sem rede, sem JavaScript e sem custo; abre em qualquer browser, também no telemóvel, e respeita o modo escuro e quem desliga as animações.
- **Nível 1 (empresa):** as 2 alas, cada departamento com todos os agentes em miniatura e o estado.
- **Nível 2 (departamento):** os lugares, o que cada um faz e os agentes maiores (estilo cápsula).
- **Nível 3 (lugar):** a tabela de cada agente: estado, último evento, run, passo, hora e se também está no MCP.
- O estado vai sempre em texto, além dos sinais do avatar; cada avatar tem nome acessível ("Agente IA …").
- O HTML vai para `pilots/` (no `.gitignore`): é gerado, não se versiona.
- **Ao vivo** (actualização sozinha) só com o OFFICE-A2; até lá, gera-se a partir dos runs.
- **Onde vive (P-85 = A):** não se publica enquanto for gerada dos runs; ao vivo, vai para o agent-network-mcp com login, junto com a caixa de aprovações (OFFICE-A4).

## 7. Próximas fases

| ID | Fase | Dono | Bloqueio |
|---|---|---|---|
| OFFICE-A2 | Eventos no Supabase (tabela só de acréscimo + Realtime) para o escritório ao vivo, do runner e das chamadas ao MCP | AMBOS | O SQL em produção e as credenciais do runner são do maestro |
| ~~OFFICE-MCP-SYNC~~ | **Feito (H-01, 2026-10-25):** `python -m plan_runner.inventory --check-mcp` compara `lib/agents.js` (MCP, repo público) com `config/mcp-agents.yaml`, no `runner-tests.yml` | CLAUDE | — |
| COM-1 | Pack Comercial: propostas, follow-ups e qualificação inbound (D2 = A), em `docs/ops/COMERCIAL.md` | CLAUDE | — |
| OFFICE-A3 | Escritório 2D com 3 níveis (empresa → departamento → lugar) a ler o snapshot | CLAUDE | — (começa com snapshots de stub) |
| OFFICE-A4 | Caixa "precisa de ti": aprovar ou recusar gates a partir do escritório, com autenticação e registo de auditoria | AMBOS | Autenticação do escritório por decidir; OFFICE-A2 |
| RUNNER-WHY-1 | O "porquê" de cada passo, aberto a partir do lugar | CLAUDE | — (já no §4) |
| OFFICE-3D-1 | Pele 3D opcional (three.js + `@pixiv/three-vrm`, MIT) sobre o mesmo snapshot | CLAUDE | — |
| OFFICE-VOZ-1 | Voz local em pt-PT, nunca na cloud | AMBOS | Sem candidato confirmado |

Fora de âmbito (decisão de 2026-10-24): humanos fotorrealistas, multijogador, nomes humanos fictícios, voz na cloud e animação de trabalho que não existe.

**Proposta para o OFFICE-A2 (NÃO aplicada; o SQL em produção é do maestro):** tabela `office_events` só com metadados (`id`, `run_id`, `type`, `at`, `step_id`, `agent_id`, `state`), RLS ligado e sem políticas para `anon`/`authenticated` (escreve o runner com a service role; a UI lê por um endpoint do servidor), e entrada na publicação do Realtime. O SQL final vai num ficheiro em `scripts/migrations/`, com query de controlo, no PR do OFFICE-A2.

## 7. Escritório animado (OFFICE-STAR-1)

A página 2D (§6) é estática. Para ver os agentes **animados**, a ponte `plan_runner.office_star` envia o estado de
cada agente ao **Star-Office-UI** (`ringhyacinth/Star-Office-UI`), que já desenha personagens a mover-se por estado.
Não desenhamos nada: lê o mesmo snapshot que a página 2D.

```bash
export STAR_OFFICE_URL=http://127.0.0.1:19000 STAR_OFFICE_JOIN_KEY=...   # a chave vem do ambiente, nunca da linha de comandos
cd runner && python -m plan_runner.office_star [--active-only] RUN_DIR...
```

| Estado do escritório | No Star-Office-UI |
|---|---|
| a trabalhar | executing |
| a pensar | researching |
| precisa de ti | syncing |
| à espera | idle |
| erro | error |
| sem telemetria | **não se envia** |

- **Sem telemetria nunca é enviado:** o Star-Office-UI não tem "desconhecido"; mostrar os 21 agentes só do MCP parados
  seria fingir que sabemos. A página 2D continua a ser a vista completa dos 110.
- **Só envia o que mudou** e lembra-se dos agentes entre execuções (`.office-star-state.json`, só o dono lê). Um agente
  com erro de envio não pára os outros; os erros nunca incluem a chave.
- **Usar `--active-only`:** o Star-Office-UI foi desenhado para poucos personagens e põe os parados todos na mesma sala:
  com 89 ficam sobrepostos e ilegíveis. Com `--active-only` só aparece quem trabalha, e a vista fica clara (testado com 8).
  Os nomes no ecrã são curtos (`id · IA`); a função e «agente IA» vão no detalhe.
- **Licença:** o código do Star-Office-UI é MIT, mas as **imagens são só para uso não comercial** (pessoal e portfólio
  privado: serve; num produto, trocar as imagens). Por isso é opcional, e a página 2D, com avatares originais, é a vista
  de licença limpa.
- **Chave com vagas para todos:** o Star-Office-UI limita cada chave a **3 agentes em simultâneo**. Para os 89, editar
  `join-keys.json` do Star-Office-UI e pôr `"maxConcurrent": 200` na tua chave. Sem isto, só os 3 primeiros entram.
- **Sinal de vida:** o Star-Office-UI dá como *offline* quem não envia nada em 5 minutos. A ponte reenvia o estado de cada
  agente a cada 120 s mesmo sem mudança, e, se o servidor perder um agente (reinício), faz entrar de novo. Para ficar
  a correr: `python -m plan_runner.office_star --watch 30 RUN_DIR...`.
- **Estado do teste:** testado a sério (2026-11-29) contra o backend real do Star-Office-UI (commit `f29c107`, de
  março de 2026): 89 agentes entraram, os estados mudaram (executing, researching, error) e o sinal de vida manteve-os
  online. Também verificada a parte visual num navegador (capturas de ecrã): cada agente aparece na zona do seu estado.
- **Cenário com cartazes de filmes:** o cenário do Star-Office-UI inclui cartazes de filmes de terceiros (por exemplo Matrix, Friends). Mais um motivo para uso só pessoal/não comercial; não publicar capturas num produto.
