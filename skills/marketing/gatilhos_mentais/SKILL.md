---
name: gatilhos_mentais
description: "Escolhe e aplica gatilhos mentais (ethos, pathos, logos) a textos persuasivos (anúncio, e-mail, página de vendas, post), 2 a 4 por peça, com limites éticos e de compliance. Nunca inventa escassez, urgência, prazos ou depoimentos."
action: gatilhos_mentais
version: 1
vertical: marketing
priority: P2
item_13: false
---

# Skill — gatilhos_mentais

Skill própria, escrita a partir de conhecimento geral de marketing e psicologia da persuasão (a divisão em ethos, pathos e logos vem da retórica clássica). Não reproduz texto de nenhuma obra de terceiros.

## Contrato do runner (obrigatório)

- Prepara; não publica, não envia e não gasta media (`act_in_production: forbidden`; gate `plan_approve`).
- Nunca inventar dados do negócio (preços, clientes, métricas, prazos, vagas): usar o que vem no plano ou pedir.
- A peça sai na língua do pedido (PT-PT ou PT-BR, conforme o negócio).
- Complementa `marketing_psychology` (modelos mentais gerais): esta skill trabalha ao nível do **texto**.

## Quando usar

- Escrever ou rever um texto persuasivo e escolher que gatilhos usar, por objetivo.
- Auditar um texto existente: que gatilhos tem, quais faltam, quais são falsos ou arriscados.

## Processo (sempre nesta ordem)

1. **Definir** objetivo (atrair, convencer, converter, reter), público, canal e estágio de consciência do leitor (não sabe do problema / sabe do problema / compara soluções / pronto para comprar).
2. **Escolher 2 a 4 gatilhos** pelas tabelas abaixo: um principal e os restantes de apoio. Nunca empilhar todos.
3. **Escrever** aplicando cada gatilho de forma concreta (número, nome, prazo real, exemplo).
4. **Auditar**: cada gatilho é verdadeiro e verificável? Passa nos limites do canal e do setor? Se não, remover.
5. **Entregar** o texto e uma linha por gatilho usado (onde aparece e porquê).

## Os três eixos

- **Ethos (credibilidade):** o leitor confia em quem fala? Usar antes de pedir qualquer decisão.
- **Pathos (emoção):** o leitor sente algo? Usar para despertar atenção e desejo.
- **Logos (razão):** o leitor consegue justificar a decisão? Usar para fechar e remover dúvida.

Regra geral: confiança antes de emoção, emoção antes de lógica de fecho. Em texto frio (público que não conhece a marca) começar por ethos.

## Ethos: credibilidade

| Gatilho | O que faz | Como aplicar no texto |
|---|---|---|
| Especificidade | Detalhe concreto parece verdade | Trocar "muitos clientes" por número e contexto real |
| Autoridade | Competência reconhecida reduz risco | Credenciais, experiência, casos e certificações verificáveis |
| Prova social | Os outros já escolheram | Depoimentos reais com nome e resultado, volume de clientes |
| Escassez | O limitado parece mais valioso | Só se o limite for real (vagas, stock, capacidade) |
| Urgência | Prazo empurra a decisão | Só com data real e consequência real |
| Prova | Demonstrar vence afirmar | Demonstração, antes e depois, teste, amostra |

## Pathos: emoção

| Gatilho | O que faz | Como aplicar |
|---|---|---|
| Imaginação | Fazer sentir o cenário | Descrever o dia depois do problema resolvido |
| Quebra de padrão | Surpresa prende atenção | Abrir contra a expectativa do formato habitual |
| Curiosidade | Lacuna de informação pede fecho | Prometer um achado e entregá-lo, sem enganar |
| Antecipação | Esperar aumenta o desejo | Contagem para lançamento, bastidores, lista de espera real |
| Medo | Perda evitável move | Mostrar o risco real de não agir, sem exagerar |
| Dor x prazer | Fugir da dor e buscar ganho | Descrever a dor atual e depois o ganho concreto |
| Compromisso e coerência | Quem deu um primeiro passo tende a continuar | Pedir um passo pequeno antes do grande (teste, resposta, simulação) |
| Grande porquê | Propósito sustenta a ação | Ligar a oferta a um motivo maior do leitor |
| Empatia | Ser compreendido gera abertura | Nomear a situação do leitor nas palavras dele |
| Identificação | "É gente como eu" | Linguagem, exemplos e histórias do mesmo universo do leitor |
| Personalização | Relevância individual | Segmentar, usar contexto do leitor, evitar texto genérico |
| Repetição | Memória por exposição | Repetir a ideia central em formas diferentes, não igual |
| Novidade | O novo chama atenção | Destacar o que mudou, sem inventar "novo" falso |
| Reciprocidade | Dar primeiro gera retribuição | Entregar valor útil antes de pedir (guia, diagnóstico, ferramenta) |
| Rima e ritmo | Frase musical é lembrada | Slogans e fechos curtos, cadência variada |
| Exclusividade | Pertencer a um grupo restrito | Acesso, comunidade ou condição realmente limitados |
| Inimigo comum | Unir contra um problema partilhado | Escolher um problema, prática ou mito como alvo, nunca pessoas |

## Logos: razão

| Gatilho | O que faz | Como aplicar |
|---|---|---|
| Escolha | Poucas opções claras decidem melhor | 2 ou 3 opções comparadas, uma recomendada |
| Contraste | Comparar torna o valor visível | Antes e depois, custo do problema vs custo da solução |
| Se... então | Regra condicional dá clareza | "Se acontecer X, então o próximo passo é Y" |
| Justificativa | Um "porque" aumenta a adesão | Dar sempre o motivo do pedido ou do preço |
| Garantia e reversão de risco | Tira o medo de errar | Garantia real, prazo de teste, condições claras por escrito |
| Simplicidade | Menos esforço, mais ação | Uma ideia por frase, um único pedido (CTA) por texto |
| Polarização | Tomar posição atrai e filtra | Defender uma tese clara, aceitando que nem todos concordam |

## Storytelling (liga todos os gatilhos)

Estrutura mínima: personagem com um desejo, obstáculo, tentativa que falha, virada, resultado, convite. Usar histórias reais e autorizadas. Para reforçar o arco de uma peça existente, usar a skill `storytelling`.

## Combinações por tipo de texto

- **Anúncio curto:** quebra de padrão + especificidade + um CTA simples.
- **E-mail frio:** personalização + empatia + reciprocidade + prova leve.
- **Página de vendas:** dor x prazer + prova + contraste + garantia + justificativa de preço + CTA único.
- **Post de redes:** curiosidade + identificação + storytelling curto.
- **Proposta ou orçamento:** autoridade + especificidade + escolha (2 a 3 pacotes) + reversão de risco.
- **Reativação de cliente:** reciprocidade + novidade + personalização.

## Limites obrigatórios

- **Nada falso:** escassez, urgência, prazos, depoimentos, números e garantias têm de ser verdadeiros e verificáveis. Se não for real, não usar o gatilho.
- **Medo sem exagero:** não explorar vulnerabilidades (saúde, dinheiro, família) nem criar pânico.
- **Decisão informada:** o texto ajuda o leitor a decidir bem, não a decidir sem pensar.
- **Setores regulados (advocacia, saúde, finanças):** as regras do setor vencem qualquer gatilho. Em serviços jurídicos, evitar promessa de resultado, captação agressiva, escassez e urgência artificiais e comparações com outros profissionais; confirmar as regras de publicidade da ordem profissional aplicável antes de publicar (usar também `compliance_check`). Em caso de dúvida, marcar o trecho para revisão humana.
- **Dados e consumo:** respeitar consentimento (e-mail, SMS) e regras de publicidade ao consumidor do país do público.

## done_when

- [ ] 2 a 4 gatilhos escolhidos, com um principal
- [ ] Cada gatilho usado é verdadeiro e verificável
- [ ] Lista curta entregue: gatilho, onde aparece, porquê
- [ ] Alertas de compliance indicados, ou "sem alertas" declarado

## Anti-padrões

- Empilhar todos os gatilhos no mesmo texto
- Escassez ou urgência falsas (contadores que reiniciam, "últimas vagas" sem limite real)
- Depoimentos, números ou casos inventados
- Medo desproporcionado ou dirigido a públicos vulneráveis
- Atacar pessoas ou concorrentes como "inimigo comum"
- Ignorar as regras de publicidade do setor regulado
