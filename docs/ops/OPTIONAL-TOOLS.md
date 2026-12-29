# Catálogo de ferramentas opcionais

> Decisões de 2026-11-25 (maestro). Este documento é um **catálogo de capacidades opcionais**, não
> um registo de estado: o estado vive no [`PENDENCIAS.md`](../initiatives/PENDENCIAS.md).
> Nada daqui vem ligado: **cada ferramenta está desligada por omissão** e só se liga por decisão
> explícita de quem usa o repo.

## Para quem é

Este repo é público e serve qualquer negócio, não só o de quem o mantém. Por isso cada ferramenta
foi avaliada com quatro perguntas, sempre com resposta sim/não:

1. **Risco de cobrança?** (custo directo, licença paga a partir de certa dimensão, consumo de quota)
2. **Risco de segurança?** (código de terceiros, binários, contas, dados pessoais, termos de uso)
3. **Boa ferramenta?** (mantida, útil, sem armadilhas conhecidas)
4. **Serve o setup público?** (útil para outros, não só para um utilizador)

Regra geral do repo: **nada pago e nada instalado sem aprovação explícita**. Tudo o que está abaixo
funciona em modo gratuito; os avisos dizem quando uma escala ou um uso diferente deixa de o ser.

## Opcionais (desligadas por omissão)

| Ferramenta | Para quê | Cobrança | Segurança | Requisitos e avisos |
|---|---|---|---|---|
| **Agent Reach** | Dar a agentes leitura e pesquisa de web, YouTube, GitHub e outras fontes | Não (MIT) | Sim, moderado | Usar só os canais **sem login**; os canais com login são experimentais. Fixar a versão ao instalar. |
| **Crawl4AI** (RECOMENDADA para extracção de páginas) | Rastrear páginas públicas e extrair estrutura e Markdown limpo para agentes (ex.: cotejo de títulos, cabeçalhos e perguntas a partir de um sitemap) | Não (Apache-2.0), a correr no próprio computador ou numa GitHub Action. **A versão "Cloud" é paga e não se usa.** | Sim, moderado | Instala um navegador (Playwright): fixar a versão (`crawl4ai==0.9.6`). Respeitar o `robots.txt` e os termos de cada site, limitar a cadência (1 pedido por segundo) e guardar só o que a tarefa pede (títulos, cabeçalhos), nunca texto integral de terceiros. Exemplo funcional em [`viannalegal-site`](https://github.com/souzalrns/viannalegal-site) (`scripts/cotejo/`). |
| **Firecrawl** (alternativa) | Rastreio e extracção de sites para LLM | Não em self-host; **a API na nuvem é paga** | Sim, moderado | Licença **AGPL-3.0**: obrigações de disponibilização do código se for exposta como serviço. Mais pesada de operar que o Crawl4AI. |
| **Crawlee** (alternativa, Node.js) | Biblioteca de rastreio e automação de navegador para sites com muito JavaScript | Não (Apache-2.0); a plataforma Apify associada é paga e não se usa | Sim, moderado | Útil se o resto da stack for Node. Mesmas regras de `robots.txt`, cadência e dados mínimos. |
| **Maxun** | Extracção de dados web sem código, com agendamento e MCP | Não, em self-host (a versão cloud é paga e não se usa) | Sim, moderado | Licença **AGPL-3.0**: quem a integrar num produto fechado tem obrigações de disponibilização do código. |
| **ScrapeGraphAI** | Extracção com LLM a partir de páginas | Não, com modelo local; API na cloud e modelos pagos só com aprovação | Sim | **RGPD/LGPD:** usar apenas para dados públicos de empresas; nunca para varrer contactos pessoais em massa. |
| **Remotion** | Vídeo programático em React | Não para indivíduos e equipas até 3 pessoas; **sim para 4 ou mais** | Não (pacote npm; tem telemetria de renders) | Equipas de 4 ou mais pessoas precisam de licença de empresa. Ver a página de licenças do Remotion antes de usar. |
| **Wan 2.x** (vídeo por IA, Alibaba) | Gerar vídeo localmente | Não (Apache-2.0) | Não | Precisa de **GPU**. O modelo T2V-1.3B pede cerca de 8 GB de VRAM; os de 14B pedem 24 GB ou mais. Sem GPU, não instalar. |
| **ComfyUI** | Fluxos de geração de imagem e vídeo, integra com o Wan | Não | Sim, moderado | Extensões ("custom nodes") de terceiros correm código: instalar só de fontes que se auditou. Precisa de GPU. |
| **Duix Avatar** | Avatar digital e clonagem de voz offline | Não para uso pequeno | Sim | Licença própria (DUIX.COM Community License, não OSI): exige atribuição e licença comercial acima de certos limites de utilizadores. **Clonar rosto ou voz só com consentimento escrito da pessoa.** Precisa de GPU NVIDIA. |
| **Caveman** | Reduzir tokens de saída dos agentes | Não (MIT) | Não | Acrescenta tokens de entrada e pode piorar respostas curtas. **Medir antes de ligar** em agentes de produção. |
| **Orca** | Orquestração de agentes Claude Code numa app de desktop | Não (MIT) | Sim, moderado | App de terceiros com acesso aos repositórios; serve quem trabalha num PC local. |
| **Amazon Chronos** | Previsão de séries temporais (vendas, procura) | Não | Não | Confirmar a licença no repositório antes de usar. Fora do núcleo de agentes de negócio. |
| **Agency Agents** (e o contains-studio) | Biblioteca de mais de 200 personas de agentes em texto | Não (MIT) | Sim, baixo | Instalar só as divisões de que precisa (o script permite) e ler os prompts antes: instalar tudo gasta contexto e duplica agentes que já tenha. |
| **Ruflo** | Meta-harness de agentes em enxame | Não (MIT) | Sim, moderado | Sobrepõe-se a um router próprio: só faz sentido a quem ainda não tem orquestração. |
| **PlanExe** | Planos com Gantt, riscos e partes interessadas a partir de uma frase | Sim, indirecta: precisa de chave de um modelo (ex.: OpenRouter) ou de conta no serviço alojado | Não | O `planwright` deste repo já cobre planeamento com Gantt; usar o PlanExe só se quiser planos mais longos. |
| **Cognee** | Memória em grafo para agentes | Sim, indirecta: gasta quota do modelo | Não | Sobrepõe-se ao RAG e à memória do repo; testar só se a memória actual mostrar limites. |
| **NotebookLM como memória externa** | Segundo cérebro pesquisável para sessões do Claude Code | Não | **Sim** | Envia o contexto das sessões para a Google: **não usar com dados de clientes**. |
| **LangGraph, CrewAI, PydanticAI** | Frameworks de agentes (todos MIT) | Não | Não | Dependências opcionais ou referência de desenho; o repo tem runtime próprio. |
| **Wren AI** | Perguntas em linguagem natural sobre bases de dados (texto para SQL), com camada semântica e servidor MCP | Não (núcleo Apache-2.0; existe versão comercial) | Sim | Dá a um modelo acesso a dados reais: ligar **só com utilizador de base de dados só de leitura**. Precisa de chave de um modelo de linguagem. |
| **agenttrace** | Relatórios locais de custo, tokens e lentidão das sessões de agentes de código | Não | Sim, baixo | Corre localmente e não envia prompts para fora. Instala-se por script (`curl … \| sh`): ler o script antes de correr e confirmar a licença no repositório. Só serve a quem usa o Claude Code no próprio computador. |
| **Claude-BugHunter** (`elementalsouls/Claude-BugHunter`, só as skills) | Conhecimento de caça a falhas para a equipe de segurança: triagem e validação de achados, relatórios, higiene de provas e metodologia, a partir de relatórios públicos de bug bounty | Não (MIT; chaves do HackerOne são opcionais e não se usam) | Sim, moderado | Decisão do maestro de 2026-12-06 (opção A: **só as skills**). Versão fixada no commit `de18e3640a613d9241cc590ae5afca0a9d646e91`: clonar, fazer `git checkout` desse commit, **ler `scripts/install.sh`** e instalar sem `--hackerone-mcp`. **Não** correr `install-community-skills.sh` (clona código de terceiros sem versão fixa). Não ligar o motor `cbh`/`engine` (recon e ferramentas activas) e ler as skills grandes antes (`osint-methodology` 94 KB, `bug-bounty` 77 KB: gastam contexto). Só em alvos próprios ou com autorização escrita; a política `offensive: forbidden` do runner não muda. |
| **mobile-agent-testers** (`pierridotite/mobile-agent-testers`) | Agentes do Claude Code usam uma app em telemóveis simulados (Android e iOS) no GitHub Actions, cada um com um perfil de utilizador, e entregam uma lista de problemas com capturas. Também testa sites no navegador do telemóvel | Não em repositório público com subscrição do Claude, desde que os créditos extra estejam desligados. **Em repositório privado gasta minutos do GitHub (macOS conta 10 vezes)**; com chave de API, paga-se por uso | Sim, moderado | MIT, versão 0.3.x, ainda recente. Decisão do maestro de 2026-12-29. **Consome muita quota:** o autor avisa que 20 agentes podem esgotar um limite de 5 horas em cerca de 15 minutos. Começar com 2 perfis Android, iniciar à mão e só com quota de sobra (ex.: ao fim da semana), nunca agendado. Criar um repositório próprio a partir do modelo, na revisão `5d7ccc9c3875`, e ler `setup.sh` antes: guarda o acesso à conta Claude nos segredos do GitHub. Só contas e dados de teste. Os achados podem estar errados e não substituem testes de login, pagamentos ou segurança. |
| **Leads (gosom/google-maps-scraper)** | Prospeção B2B: extrai empresas, contactos e sites do Google Maps para uma tabela `leads` | Não (MIT, runner gratuito) | Sim, moderado | Só dados de **empresas**; RGPD/LGPD e termos do Google Maps. Guia em [`LEADS.md`](./LEADS.md). |

## Práticas adoptadas (não são instalação)

| Prática | O que fazer |
|---|---|
| **Loops de agente** (`/loop`, `/goal`, `/schedule` do Claude Code) | Usar com critério de paragem e **teto de ciclos** definidos; consomem a quota de utilização. |
| **GSAP + ScrollTrigger** | Opção de animação para projectos visuais novos; confirmar os termos da licença no momento de usar. |
| **Plugin `security-guidance`** (Anthropic) | O Claude revê o próprio código à procura de vulnerabilidades durante a sessão | Gratuito, mas as revisões consomem quota de utilização. Em sessões na nuvem, declarar `enabledPlugins` em `.claude/settings.json` do repo. Activar só nos repos que vão para produção. |
| **public-apis** | Lista de consulta para o agente de radar de ferramentas; nada a instalar. Cada API listada tem regras próprias e algumas são pagas. |
| **Metodologia de análise de conteúdo** | Dissecar gancho, virada e fecho de conteúdos de referência (links fornecidos pelo utilizador, transcritos pelo pipeline existente). **Não** descarregar posts de redes sociais com contas pessoais: viola os termos das plataformas e arrisca bloqueio. |

## Adiadas (sem hardware para testar)

Não são más: o mantenedor não as consegue testar na máquina actual e por isso não as instala. Reavaliam-se quando houver o hardware.

| Ferramenta | O que faz | Quando reavaliar |
|---|---|---|
| **AirLLM** | Correr modelos grandes em placas gráficas pequenas (lenta: carrega o modelo por camadas) | Quando o mantenedor trocar de máquina e tiver GPU. Sem custo nem risco de segurança conhecidos. |

## Avaliadas e não adoptadas

Só entram aqui as que são más **para qualquer utilizador** (imaturas, arquivadas ou com risco de segurança). "Não serve a um utilizador em particular" não é razão para recusar: vai para os opcionais, com o aviso.

| Ferramenta | Razão |
|---|---|
| **Obscura** (navegador headless em Rust) | Projecto muito novo, binário de terceiros, anti-fingerprint com uso dual. Reabrir só com versão estável 1.x e um caso real de falha do Playwright. |
| **gstack** | Modo de equipa que se actualiza sozinho em silêncio, compila um binário e inclui um comando de cookies do navegador. Fica só como link de referência. |
| **LearnHarness** | App de estudo imatura (v0.6), instalador sem assinatura; os cursos continuam na skill `/teach`. |
| **Vanna AI** | Repositório principal arquivado (só leitura) a 2026-03-29. A alternativa mantida é o Wren AI, nos opcionais. |

## Como acrescentar uma ferramenta a este catálogo

1. Responder às quatro perguntas acima, **com sim/não**, e decidir na hora (instalar ou não). Não deixar "para avaliar".
2. Confirmar licença, custos e requisitos na fonte oficial, e citar a fonte.
3. Entrar sempre **desligada por omissão**, com os avisos de custo, licença e segurança na tabela.
4. Qualquer ferramenta que escreva em produção ou use contas pessoais precisa de decisão do maestro (regra 7 do `PENDENCIAS.md`).
