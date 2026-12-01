# Fase 9: Riscos, plano e cronograma

**Objetivo:** transformar tudo o que foi decidido em implantações com etapas testáveis, organizadas em galhos (frentes de trabalho), marcos e prazos, com dependências claras e riscos sob controle. É aqui que nasce a implantação quase automática.

## Rodadas de perguntas

**Rodada 1:**

1. "O que mais te preocupa nesse projeto, o que pode dar errado?" Proponha os 3 a 5 riscos que você viu nas fases anteriores.
2. "Qual a data do primeiro lançamento? Quer marcos no meio, como uma demonstração ou um beta?" Proponha os marcos: Fundação, MVP, Beta, Lançamento.
3. "Quantas horas por semana vão para o projeto?" Isso calibra os prazos.

**Rodada 2:** mostre o plano proposto (implantações por marco, com prazos) e pergunte o que mudar.

## Checklist do profissional

**Registro de riscos (arc42 §11):**

- Para cada risco: probabilidade, impacto, mitigação, dono e gatilho.
- Riscos técnicos, de prazo, de pessoas, de dependências externas e de premissas não validadas.
- Ataque os maiores riscos cedo no plano: protótipo ou prova de conceito na fundação.

**Quebra do trabalho (WBS) em implantações:**

- Uma implantação é uma entrega coerente, com valor ou que reduz risco, que dá para nomear: "Banco de dados da agenda", "Login", "Agendamento pelo paciente".
- Cada etapa é independente e testável, de meio dia a um dia de trabalho, e cabe numa sessão. Tem um `teste` que prova o resultado e um `aceite`, o critério em uma frase. Etapa sem teste possível usa `verificacao`.
- Etapa grande vira **tópico com mini-etapas** (`IMP-X-0001.2.1`). O tópico só fecha depois das mini-etapas, e o teste dele confere o conjunto.
- Quando uma etapa precisa de menos regras que a implantação inteira, dê a ela `refs` próprias. O pacote dela fica menor.
- Cada implantação lista em `refs` **só** as características e ADRs de que as etapas precisam. Essa precisão é o que torna o pacote pequeno.
- Mudanças em regras causadas pela implantação vão em "## Mudanças em características".

**Ordem recomendada:**

1. **Fundação:** repositório, padrões, CI, banco, deploy de um "olá mundo". Isso valida a stack e o pipeline cedo.
2. **Esqueleto andante:** uma fatia fina de ponta a ponta de uma jornada (tela, API, banco).
3. **Funcionalidades Must,** por valor e risco.
4. **Should,** se couber.
5. **Endurecimento:** desempenho, segurança, observabilidade e acessibilidade, verificados contra as metas da fase 4.

**Galhos, fronteira de código e spikes:**

- São frentes que podem andar em paralelo. Ex.: `BASE-01` fundação, `BACK-01`, `FRONT-01`, `DADOS-01`, `INFRA-01`.
- Um agente ou uma sessão por galho, em `git worktree` separado.
- Defina `escopo` nas implantações (ex.: `--escopo "src/db/**,tests/db/**"`) e `teste_integracao` para validar o galho antes do merge (`ctx galho integrar`).
- Cadastre caminhos de contrato compartilhado (`ctx galho contratos add "schema/**"`, `types/**`, `openapi/**`). Pela regra *contract-first*, mudanças em contrato compartilhado viram etapa pré-requisito (`depende_de`) antes de paralelizar galhos que dependem dela.
- Para protótipos ou validação de hipóteses incertas, crie com `--spike`: roda leve, sem burocracia, e só promove o que ficar.
- Antes de fechar a fase, rode `ctx galho checar` para confirmar que não há sobreposição de escopo ou contrato entre galhos independentes.

**Marcos e prazos:**

- Cada implantação tem `marco` e `prazo`.
- `depende_de` define a ordem e o caminho crítico. Aquilo de que outras dependem tem prazo antes.
- Reserve 20 a 30% de folga.
- Estime em tamanhos (P = 1 dia, M = 2 a 3 dias, G = 1 semana) e converta para datas pelas horas por semana.

**Planejamento em ondas:** detalhe as etapas só do próximo marco/galho. Os marcos seguintes ficam como rascunho curto (3 a 5 linhas) ou em `IDE`, com uma etapa "Detalhar etapas" no início quando chegar a hora.

## O que gravar

- `RIS-*`: um MD por área com riscos relevantes, ex.: `RIS-NEG` "Riscos do projeto", com os itens no formato de risco.
- As implantações:

```
ctx novo implantacao --subcategoria DAD --titulo "Banco de dados da agenda" --galho BACK-01 \
  --marco MVP --prazo 2027-01-15 --importancia 1 --depende-de IMP-INF-0001 \
  --escopo "src/db/**,tests/db/**" --teste-integracao "pytest tests/integracao" \
  --refs RG-DAD-0001,RG-DAD-0002,ADR-0002 \
  --etapa "Modelo de dados | pytest tests/test_modelo.py | Consultas não se sobrepõem" \
  --etapa "> Tabela de pacientes | pytest tests/test_modelo.py -k paciente | Nome e telefone obrigatórios" \
  --etapa "> Tabela de consultas | pytest tests/test_modelo.py -k consulta | Horário único por profissional" \
  --etapa "Seed de dados de exemplo | python scripts/seed.py --check | 3 clínicas e 20 pacientes de teste"
```

- O formato de `--etapa` é `"Título | teste | aceite"`; comece com `>` para criar uma mini-etapa da etapa anterior. Quando não houver teste automático, troque o comando por `verificar: o que conferir` (a etapa ganha o campo `verificacao`). Depois: `ctx etapa add IMP-... --dentro N` e `ctx etapa editar <ETAPA> refs=... aceite=... escopo=...`.
- Depois de criar, rode `ctx cronograma` e `ctx galho checar`. Eles mostram conflitos de prazo, dependências, atrasos e sobreposição de escopo/contratos. Ajuste com `ctx editar IMP-... prazo=... depende_de=... escopo=...`.
- `ctx proxima --todas` mostra o que pode começar já e o que está aguardando dependência.

## Fechamento

1. Mostre os marcos com as datas, as implantações de cada marco (título, galho, prazo), o caminho crítico e os 3 maiores riscos com mitigação.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.9 --verificado "resumo aprovado pela pessoa"`.
