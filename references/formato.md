# Formato dos MDs

Todo MD do método começa com frontmatter em YAML simples: `chave: valor`, listas `[a, b]` e, só em `etapas`, uma lista de itens. Crie sempre com `ctx novo`. Mude campos com `ctx editar`, que valida antes de gravar e desfaz se a mudança criar erro. Mude etapas com `ctx etapa editar`.

## IDs e pastas

| Tipo | ID | Pasta |
|---|---|---|
| característica | `<CAT>-<SUB>-0001`, ex.: `RG-SEG-0001` | `contexto/caracteristicas/<CAT>/<SUB>/` |
| implantação | `IMP-<SUB>-0001`; etapas `IMP-<SUB>-0001.1`; mini-etapas `IMP-<SUB>-0001.1.1` | `contexto/implantacoes/<SUB>/` |
| decisão (ADR) | `ADR-0001` | `contexto/decisoes/` |
| aprendizado | `APR-0001` | `contexto/aprendizados/` |

- O nome do arquivo é `<ID>-<slug-do-titulo>.md`.
- O ID nunca muda. Se o título mudar, o arquivo pode manter o slug antigo.
- Os códigos (2 a 5 letras ou números, maiúsculos) ficam em `contexto/categorias.json`:

```json
{"categorias": {"RG": {"nome": "Regras", "sinonimos": ["regra", "norma"]}},
 "subcategorias": {"SEG": {"nome": "Segurança e privacidade", "sinonimos": ["seguranca", "lgpd"]}}}
```

- **Categorias padrão:** RG regras, OBJ objetivos, IDE ideias, RIS riscos e premissas.
- **Subcategorias padrão:** NEG negócio e produto, RES restrições, ARQ arquitetura, DAD dados, QUA qualidade, SEG segurança e privacidade, INF infraestrutura e entrega, OBS observabilidade, TST testes, UX experiência e interface.
- **Cadastro de códigos novos:** `ctx categoria add` e `ctx subcategoria add`. Os dois recusam nomes e sinônimos parecidos com os já existentes.
- **Códigos reservados:** IMP, ADR e APR.
- **Nível extra:** o campo `tema` agrupa características dentro de uma subcategoria. Ex.: SEG com os temas "Autenticação" e "APIs". Não muda o ID.

## Característica

```yaml
id: RG-SEG-0001
tipo: caracteristica
categoria: RG
subcategoria: SEG
tema: APIs                # opcional: nível extra no índice
titulo: Proteção das APIs
importancia: 1            # 1 (mais alta) a 5
protegida: true           # opcional: só muda com aprovação explícita da pessoa
sempre: false             # opcional: true só para invariantes globais (máx. 5)
aplica_em: [ARQ, "src/api/**"]  # opcional: entra automaticamente por subcategoria, galho ou caminho
status: ativa             # ativa | obsoleta
substituida_por: null     # obrigatório quando obsoleta
sinonimos: [rotas, endpoints]   # ajuda a busca
refs: []                  # outras características ou ADRs relacionados
skills: []                # skills do projeto ligadas a este assunto
criado: 2026-12-01
```

**Injeção automática no pacote (`sempre` e `aplica_em`):**
- **`sempre: true`:** invariante global — entra em todo pacote de implantação (inclusive spikes). Mantenha poucas e curtas (o validador avisa acima de 5).
- **`aplica_em`:** lista de códigos de subcategoria (`ARQ`, `DAD`), galhos (`galho:BACK-01`) ou padrões de caminho (`"src/api/**"`, `"*.sql"`). Entra automaticamente no pacote de qualquer implantação/etapa que case com o código ou cujo `escopo` sobreponha o padrão. Padrão sem barra, como `"*.sql"`, vale em qualquer pasta (como no `.gitignore`). Padrão que começa com coringa entra quando o escopo já tem arquivo que case com ele, ou, por precaução, quando o escopo ainda está vazio: assim a regra de `*.sql` entra no galho do banco, mas não no da interface. Sem `escopo` declarado, regra por caminho não entra no pacote, mas o `ctx concluir` avisa quando um arquivo alterado cai nela.
- O `ctx pacote` monta o contexto em **3 camadas** (invariantes `sempre` + escopo `aplica_em` + `refs` explícitas) e ainda faz uma pré-checagem determinística sugerindo regras relacionadas fora das `refs`. O `ctx impacto` (com ou sem `--reavaliar`) também rastreia regras aplicadas por `sempre` e `aplica_em`.

O corpo tem três seções:

- **`## Conteúdo`:** itens em bullets, um por linha. É onde as mudanças das implantações são aplicadas.
- **`## Contexto`:** o porquê, citando ADRs.
- **`## Histórico`:** preenchido pelo ctx e por `ctx registrar`.

**Mudar o conteúdo fora de uma implantação:** `ctx conteudo RG-SEG-0001 adicionar "item"` (ou `remover "item"`), com `--motivo`. O ctx grava o item, a linha datada no Histórico e mostra o impacto. Durante uma etapa ativa, a trava vale também aqui (`--forcar` para passar por cima).

**Regra protegida (`protegida: true`):** para o que só a pessoa pode mudar, como objetivos de negócio, regras legais, segurança e dados pessoais.

- Nasce com `ctx novo caracteristica ... --protegida` ou passa a ser com `ctx editar <ID> protegida=true`. Proteger não pede aprovação; desproteger pede.
- Muda só pelo ctx, com `--aprovado "quem aprovou e o quê"`: `ctx conteudo`, `ctx editar`, `ctx obsoleta` e, quando a mudança vem de uma implantação, `ctx concluir`. O texto da aprovação vai para o Histórico (`· aprovado: ...`) e para o commit (`Aprovado: ...`).
- O hook do Claude Code bloqueia a edição direta do arquivo.
- O pre-commit vale para qualquer ferramenta: barra a mudança fora do Histórico sem uma linha nova com `aprovado:`, e barra Histórico reescrito (ele só cresce).
- Em equipe, dá para somar a proteção do próprio git: CODEOWNERS na pasta das regras protegidas e revisão obrigatória no branch principal.

**Formato dos itens:**

| Categoria | Formato do item | Exemplo |
|---|---|---|
| RG | regra verificável | "Toda rota pública deve ter rate limit de 60 req/min por IP" |
| OBJ | resultado mensurável | "Paciente agenda em até 3 cliques e menos de 1 minuto" |
| RIS | risco ou premissa com mitigação | "Risco: ... \| probabilidade: média \| impacto: alto \| mitigação: ... \| dono: ..." ou "Premissa: ... (validar até AAAA-MM-DD)" |
| IDE | ideia em aberto | "Ideia: ... \| por quê: ... \| quando reavaliar: ..." |

## Implantação

```yaml
id: IMP-DAD-0001
tipo: implantacao
subcategoria: DAD
titulo: Banco de dados da agenda
galho: BACK-01            # frente de trabalho; um agente por galho
importancia: 1
status: pendente          # pendente | em_andamento | concluida | bloqueada
spike: false              # opcional: true para galho de exploração/protótipo leve
marco: MVP                # agrupa no cronograma
prazo: 2027-01-15         # AAAA-MM-DD
depende_de: [IMP-ARQ-0002]   # precisam terminar antes (ciclos são recusados)
escopo: ["src/db/**", "tests/db/**"]   # opcional: fronteira de arquivos do galho
teste_integracao: "pytest tests/integracao"  # opcional: rodado por ctx galho integrar
refs: [RG-DAD-0001, RG-SEG-0001, ADR-0002]   # o que as etapas precisam
skills: []
criado: 2026-12-01
etapas:
  - id: IMP-DAD-0001.1
    titulo: Modelo de pacientes e consultas
    status: pendente      # pendente | em_andamento | concluida | bloqueada
    teste: "pytest tests/test_modelo.py"
    aceite: "Duas consultas não ocupam o mesmo horário do mesmo profissional"
  - id: IMP-DAD-0001.1.1          # mini-etapa do tópico .1
    titulo: Tabela de pacientes
    status: pendente
    teste: "pytest tests/test_modelo.py -k paciente"
    aceite: "Paciente exige nome e telefone válidos"
    refs: [RG-DAD-0001]           # só o que esta mini-etapa precisa
    escopo: ["src/db/pacientes.py"]  # opcional: recorte de arquivos desta etapa
  - id: IMP-DAD-0001.2
    titulo: Revisar textos da tela
    status: pendente
    teste: ""
    verificacao: "conferir no navegador com a pessoa"
    aceite: "Textos aprovados pela pessoa"
```

**Etapas, mini-etapas e tópicos:**

- Uma etapa com mini-etapas vira um tópico. Ele só pode ser concluído depois de todas as mini-etapas.
- `ctx proxima` respeita essa ordem.
- Quando uma mini-etapa é adicionada a um tópico já concluído, o tópico é reaberto.
- Crie mini-etapas com `ctx etapa add IMP-... --dentro N`, ou com `--etapa "> Título | teste | aceite"` no `ctx novo implantacao`.

**Campos das etapas:**

- **`teste`:** comando que prova que a etapa funciona. O `ctx concluir` roda esse comando e só conclui se ele passar.
- **`verificacao`:** usada quando não dá para automatizar. Exige `ctx concluir --verificado "..."`.
- **`aceite`:** o critério de aceite, em uma frase. O validador avisa quando uma etapa aberta não tem.
- **`refs`:** opcional. Quando existe, o pacote usa estas refs no lugar das refs da implantação. Uma mini-etapa sem `refs` usa as do tópico.
- **Campos gravados pelo ctx:** `concluida_em` e `verificado`.
- **`migrada: true`:** marca etapas que já vieram concluídas de uma migração e por isso não têm commit.

**Corpo da implantação:**

- `## Objetivo`
- `## Escopo das etapas`
- `## Mudanças em características`
- `## Notas`
- `## Histórico` (preenchido pelo ctx)

**Mudanças em características.** Uma linha por mudança, fora de comentários:

```
- RG-SEG-0001 ADICIONAR: Toda rota pública deve ter rate limit
- RG-SEG-0001 REMOVER: texto exato do item que sai
```

Quando a última etapa é concluída, o ctx faz três coisas:

1. Aplica cada linha no "## Conteúdo" da característica.
2. Registra a mudança no "## Histórico" da característica.
3. Marca a linha como `[aplicada AAAA-MM-DD]`.

Um REMOVER que não encontra o texto exato interrompe a conclusão sem alterar nada.

**Reavaliação.** `ctx impacto <ID> --reavaliar` reabre as implantações concluídas que usam a característica. Cada uma ganha a etapa "Reavaliar conforme <ID>", com teste, critério de aceite e refs, e o motivo fica no histórico dela.

**Implantação de arquitetura inicial.** É criada por `ctx descoberta --iniciar` (modo completo, 10 fases) ou `ctx descoberta --iniciar --modo rapido` (3 fases: visão/MVP, restrições/invariantes e primeiro galho), com `descoberta: true` e `descoberta_modo`. `ctx descoberta --expandir` adiciona as fases restantes quando o projeto crescer e, como o plano do modo rápido veio antes de dados, arquitetura e segurança, uma etapa "Replanejar galhos e etapas" antes da revisão final. As etapas dela não travam as características.

**Spike (galho de exploração).** Criado com `ctx novo implantacao ... --spike` (`spike: true`). Não gera avisos por falta de `aceite` ou teste automatizado e recebe no pacote apenas `refs` explícitas + invariantes (`sempre: true`). Ao concluir, o que foi validado vira característica/implantação formal; o descartado vira ADR.

## Etapa ativa e trava

- `ctx pacote <ETAPA>` marca a etapa como ativa em `contexto/.estado/ativas.json`. Esse estado é local e fica fora do git.
- Enquanto houver uma etapa ativa de implantação:
  - o hook bloqueia a edição de `contexto/caracteristicas/`;
  - `ctx editar`, `ctx conteudo` e `ctx obsoleta` recusam mudar características, a não ser com `--forcar`.
- `ctx concluir` libera a etapa. Também guarda quais arquivos já estavam alterados antes do pacote, avisa se algo saiu do `escopo`, tocou contratos compartilhados ou caiu numa regra de `aplica_em` por caminho que não estava no pacote, e o commit da etapa leva só o que mudou depois.
- `ctx etapa ativas` lista as etapas ativas. `ctx etapa liberar [ETAPA]` libera uma ou todas.
- Uma marcação com mais de 24 horas é ignorada.
- `ctx pacote --consulta` lê o pacote sem ativar a etapa.

## Várias sessões ao mesmo tempo e paralelismo seguro

- **Hash como pré-condição.** Todo MD que o ctx lê guarda o hash (SHA-256) do arquivo. Antes de gravar, o ctx confere o hash de novo; se outra sessão, IA ou pessoa mudou o arquivo no meio, ele não grava nada e pede para rodar o comando de novo. Quando um comando grava vários arquivos, confere todos antes de gravar o primeiro, para nunca gravar pela metade.
- **`ctx concluir` relê os MDs depois do teste**, que pode levar minutos. Se outra sessão concluiu a mesma etapa nesse meio-tempo, ele para sem alterar nada.
- **Fronteira de código (`escopo`) e contratos (`contratos`):** cada galho declara `escopo` nas implantações, e o projeto registra caminhos de contrato compartilhado (ex.: `schema/**`, `types/**`, `openapi/**`) em `contexto/categorias.json` via `ctx galho contratos add "<padrao>"`.
- **`ctx galho checar`:** analisa galhos abertos sem `depende_de` entre si e alerta sobre sobreposição de `escopo` ou toque simultâneo no mesmo contrato compartilhado (regra *contract-first*: extrair a mudança de contrato para uma etapa pré-requisito). Contrato que começa com coringa (ex.: `**/*.proto`) conta para o galho cujo escopo já tem arquivo desse tipo, ou cujo escopo ainda está vazio.
- **Galhos em paralelo** trabalham em `git worktree` separados (ver a seção 6 da skill) e passam pelo **portão de integração** antes do merge na branch principal. No worktree do galho, rode `git merge main` e depois `ctx galho integrar <GALHO> [--base main] [--teste "..."] [--sem-teste]`. O portão:
  - recusa o galho se a branch principal ainda não estiver mesclada nele, porque precisa testar o código já integrado;
  - roda `ctx validar` completo, inclusive índices em dia;
  - roda o `teste_integracao` das implantações do galho e o das implantações de outros galhos cujo `escopo` o galho alterou (`git diff main...HEAD`);
  - falha quando não há nenhum teste de integração para rodar. `--sem-teste` aceita só a validação.

## Via expressa (hotfix) e reconciliação assistida

- Em urgências, commite direto com prefixo `hotfix:` (ex.: `hotfix: corrige timeout no webhook`), sem precisar abrir etapa na hora.
- `ctx reconciliar` reúne todos os commits `hotfix:` e commits fora do fluxo ainda não reconciliados, lê o `git diff`, cruza com etapas concluídas e regras (`refs` e `aplica_em`) e grava `contexto/reconciliacoes/AAAA-MM-DD.md` com uma **Tabela de Reconciliação**.
- A IA preenche as propostas a partir do diff; a pessoa aprova ou dispensa cada linha.
- `ctx reconciliar --marcar <hash> [--id <ID>] --nota "..."` confere se o commit existe e fecha o commit (gravando no `## Histórico` do MD indicado ou em `contexto/reconciliacoes/registro.md`), retirando-o de `ctx reconciliar --status`, `ctx auditar` e da seção 7 de `ctx consolidar`.

## Decisão (ADR, modelo MADR)

```yaml
id: ADR-0001
tipo: decisao
titulo: Usar PostgreSQL como banco principal
status: aceita            # proposta | aceita | rejeitada | substituida
subcategoria: DAD
refs: [RG-DAD-0001]
criado: 2026-12-01
```

O corpo tem estas seções:

- Contexto e problema
- Critérios de decisão
- Opções consideradas
- Decisão
- Alternativas descartadas e por quê
- Consequências, incluindo o que faria revermos a decisão

Uma decisão implícita, que já estava no código, é registrada com status `aceita` e com a frase "decisão já existente no código, registrada em AAAA-MM-DD" no contexto.

## Aprendizado

```yaml
id: APR-0001
tipo: aprendizado
titulo: Índices antes de carregar dados
implantacao: IMP-DAD-0001
status: registrado        # registrado | virou_regra | descartado
vira_regra: [RG-DAD-0003] # características criadas ou alteradas por esta lição
criado: 2026-12-01
```

## Falhas de teste

Quando o teste de `ctx concluir` falha, o ctx grava uma linha em `contexto/.estado/falhas.jsonl` com data, etapa, comando, código de saída, o fim da saída e uma assinatura do erro. A assinatura é a linha mais característica do erro, sem números nem caminhos, e é ela que agrupa a mesma falha em etapas diferentes. O arquivo é local, fora do git: é evidência para a consolidação, não registro oficial.

## Consolidação

`ctx consolidar` grava `contexto/consolidacoes/AAAA-MM-DD.md`. O período começa na data da última consolidação (ou no início do projeto); `--desde AAAA-MM-DD` muda isso.

O arquivo tem 8 seções de evidência, levantadas sem IA:

1. Implantações concluídas no período, com as notas.
2. Aprendizados com status `registrado`, que ainda não viraram regra.
3. Testes: falhas por etapa, a mesma falha repetida e etapas concluídas sem teste automático.
4. Regras com 2 ou mais linhas de Histórico no período.
5. Possíveis duplicadas na mesma subcategoria: título 75% parecido ou conteúdo 60% em comum.
6. Possivelmente desatualizadas: regras sem uso há mais de `--dias` (padrão 90) e implantações abertas que usam regra obsoleta.
7. Mudanças fora do fluxo, como em `ctx auditar`.
8. Os critérios da pessoa, copiados de `contexto/consolidacoes/criterios.md`.

Depois vem a tabela de Propostas, que a IA preenche e a pessoa decide:

```markdown
| # | Tipo | Alvo | Proposta | Evidência | Frequência | Decisão |
|---|---|---|---|---|---|---|
| 1 | novo teste | IMP-SEG-0001.2 | Testar o bloqueio antes de implementar | 2 falhas iguais em IMP-SEG-0001.2 | 2 | pendente |
```

- **Tipos:** nova regra, mudar regra, juntar, tornar obsoleta, novo teste, nova etapa, nova skill, critério.
- **Decisão:** pendente, aceita, rejeitada ou aplicada. Só a pessoa aceita ou rejeita.
- `criterios.md` tem o frontmatter `a_cada: 5`: depois desse número de implantações concluídas, o `ctx concluir` lembra de consolidar.
- `ctx consolidar --status` mostra as propostas sem decisão e as aceitas ainda não aplicadas. `ctx resumo` mostra uma linha com isso.
- Uma segunda consolidação no mesmo dia precisa de `--substituir`.

## Testes de busca

O arquivo `contexto/testes-busca.json` guarda perguntas reais e os IDs que a busca deveria achar:

```json
[{"pergunta": "quais as regras de segurança das rotas?", "esperado": ["RG-SEG-0001"]}]
```

`ctx testar-busca` confere se cada resposta esperada aparece entre os 5 primeiros resultados. Rode o teste sempre que a base crescer.

## Índices gerados (`contexto/indices/`, não editar)

- `README.md`: índice geral e códigos.
- `caracteristicas/<SUB>.md`: por categoria e tema.
- `implantacoes/<SUB>.md`.
- `arvore/README.md` e `arvore/<galho>.md`: status por galho, com as mini-etapas recuadas.
- `cronograma.md`: implantações por marco.
- `arquitetura.md`: visão de arquitetura no estilo arc42, montada a partir dos MDs ativos.
- `decisoes.md` e `aprendizados.md`.
- `historico.md` e `historico/<SUB>.md`: o histórico geral e o histórico por subcategoria.

## Hooks e arquivos instalados

- **PreToolUse, `ctx hook-guarda`:** bloqueia a edição de `contexto/indices/` sempre, a de `contexto/caracteristicas/` enquanto houver etapa ativa de implantação, e a de qualquer característica protegida.
- **PostToolUse, `ctx hook-pos-edicao`:** reindexa e valida sempre que um MD de `contexto/` é salvo (menos índices, migração, modelos, consolidações e reconciliações). Os erros voltam para a IA corrigir.
- **`.git/hooks/pre-commit`:** roda `ctx validar --hook-git`, que também barra mudança em característica protegida sem aprovação registrada.
- **`.gitignore`:** deixa `contexto/.estado/` e `contexto/__pycache__/` fora do git.
- **`.gitattributes`:** fixa o fim de linha LF em `contexto/**` e no AGENTS.md, para evitar diffs falsos no Windows. O ctx também preserva o fim de linha de cada arquivo que regrava.
- **`--ferramentas`:** cria arquivos de instrução que só apontam para o AGENTS.md:
  - `GEMINI.md`, que importa o AGENTS.md;
  - `.cursor/rules/metodogalhos.mdc`;
  - `.github/copilot-instructions.md`.
- **No Windows:** se o hook não encontrar o Python, troque `python` pelo caminho completo dele em `.claude/settings.json`.
