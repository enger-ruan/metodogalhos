# Fase 6: Arquitetura da solução

**Objetivo:** desenhar as partes do sistema, como elas conversam e com o que elas falam do lado de fora. Escolher o estilo e a stack com base nos atributos de qualidade (fase 4) e nas restrições (fase 3), não em moda.

## Rodadas de perguntas

**Rodada 1:**

1. "Vai ter site, aplicativo de celular, ou os dois?" Sugira o mínimo que atende as jornadas da fase 2.
2. "Tem algo que roda sozinho em horários definidos ou que demora para processar?" Exemplos: lembretes, relatórios, importações. Isso indica a necessidade de workers e filas.
3. Proponha o estilo: "Para o seu caso, sugiro um sistema único bem dividido em módulos (monólito modular) com um banco só. É mais simples e barato, e dá para separar depois se crescer muito. Pode ser?"

**Rodada 2:**

4. Proponha a stack (linguagem, framework, banco, hospedagem), justificada pelas fases 3 a 5. Mostre 1 ou 2 alternativas e por que você não as recomenda.
5. "Para cada serviço de fora (pagamento, e-mail...): o que acontece se ele cair?" Proponha a reação: tentar de novo, avisar, enfileirar.

## Checklist do profissional

**C4, nível 1 (contexto):** o sistema no centro, os perfis de usuário e os sistemas externos, com o que cada um troca.

**C4, nível 2 (containers):** front-end, API ou back-end, banco, cache, fila, workers e armazenamento de arquivos. Para cada um: tecnologia, responsabilidade e como se comunica (HTTP, eventos, filas).

**Estilo arquitetural:**

| Estilo | Quando faz sentido |
|---|---|
| Monólito modular | Padrão para equipe pequena e início de produto |
| Serviços separados | Só com motivo forte: escala muito desigual, times independentes, isolamento de falha |
| Serverless | Carga irregular, operação mínima |
| Orientado a eventos | Integrações assíncronas, desacoplamento |

Registre o estilo escolhido em ADR, com os trade-offs.

**Módulos:** limites alinhados ao domínio (bounded contexts, fase 5), com responsabilidade única e dependências em uma só direção.

**Integrações:**

- Contrato: OpenAPI, schemas.
- Autenticação.
- Timeouts, retries com backoff e idempotência.
- Comportamento quando o serviço externo falha (circuit breaker, fila).
- Webhooks assinados.

**APIs:** estilo (REST, GraphQL, RPC), versionamento, paginação, padrão de erros e limites de taxa.

**Conceitos transversais (arc42 §8):**

- tratamento de erros;
- configuração por ambiente;
- logs;
- internacionalização;
- fuso horário;
- upload de arquivos;
- e-mails e notificações;
- cache.

**Stack:** maturidade, a equipe domina, comunidade, custo, encaixe com a hospedagem. Evite novidade sem motivo.

**Decisões caras e difíceis de reverter** (banco, estilo, linguagem, provedor de nuvem, autenticação) sempre viram ADR.

## O que gravar

- `RG-ARQ` "Contexto do sistema (C4 nível 1)": atores e sistemas externos, um item cada, com o que trocam. Opcional: `mermaid flowchart` em Contexto.
- `RG-ARQ` "Containers (C4 nível 2)": cada container com tecnologia, responsabilidade e comunicação.
- `RG-ARQ` "Módulos e responsabilidades": um item por módulo, com o que ele faz e de quem depende.
- `RG-ARQ` "Integrações externas": serviço, uso, contrato, comportamento em falha.
- `RG-ARQ` "Padrões de API e conceitos transversais": erros, paginação, versionamento, configuração, fuso, i18n.
- `RG-ARQ` "Mapa do repositório": um item por pasta, no formato "`pasta/` → o que guarda → MDs ligados". Inclua código, dados, mídia, scripts e o `contexto/`. É ele que faz a pessoa (e a IA) saber onde fica cada parte do projeto, inclusive os arquivos grandes, sem abrir pastas.
- ADRs: estilo arquitetural, stack principal, hospedagem e cada integração crítica, sempre com as alternativas descartadas.
- `RIS-ARQ` para pontos de falha únicos e dependências externas frágeis.

## Fechamento

1. Resuma containers, módulos, integrações e as decisões (ADRs) com o que foi descartado.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.6 --verificado "resumo aprovado pela pessoa"`.
