# Método Galhos

> [!WARNING]
> **Skill em fase de testes.** Ainda não use em projetos reais ou em produção. Por enquanto, teste em projetos novos, de exemplo ou numa cópia do seu projeto. Em projetos em andamento, a migração move arquivos e faz commits, e alguns pontos ainda estão sendo corrigidos. Se encontrar um problema, abra uma issue.

**O contexto é do projeto, não do chat.**

Método Galhos é um jeito de organizar projetos feitos com IA para que nada dependa da memória de uma sessão. Regras, decisões, etapas e o porquê de cada escolha ficam no próprio projeto, em arquivos Markdown versionados e ligados entre si por IDs. Cada sessão da IA lê só o que a tarefa precisa, termina com teste e commit, e a próxima sessão, de qualquer IA ou pessoa, continua de onde a anterior parou.

Este repositório é a **skill** que aplica o método. Ela segue o padrão aberto de skills ([Agent Skills](https://agentskills.io), o formato `SKILL.md`), lido por Claude Code, Codex, Gemini CLI, GitHub Copilot, Cursor e outras ferramentas. Numa IA sem suporte a skills, o instalador e o `AGENTS.md` fazem o mesmo trabalho.

- [Por que](#por-que)
- [Como o método funciona](#como-o-método-funciona)
- [Os cinco pilares](#os-cinco-pilares)
- [Instalação](#instalação)
- [Como usar](#como-usar)
- [Perguntas que sempre aparecem](#perguntas-que-sempre-aparecem)
- [Referências](#referências)

## Por que

O método nasceu num projeto real com cerca de 2.300 MDs, quase 20 mil etapas concluídas e mais de 200 skills. Saber por que uma decisão foi tomada há seis meses leva segundos e gasta uma fração mínima de tokens. Um chat que guardasse todo esse contexto precisaria de milhões de tokens, e ainda assim responderia pior.

A maioria dos projetos feitos com IA guarda o histórico numa sessão qualquer. A IA lê o código para tentar adivinhar como X foi feito, gasta muitos tokens e devolve algo incompleto. E o que foi cogitado e descartado nem está no código, então não há como achar.

A capacidade de produzir com IA está ficando igual para todo mundo. O que diferencia é o contexto construído em volta dela. Inteligência sozinha não se acumula: sem memória, a tarefa 50 não sai melhor que a tarefa 1.

## Como o método funciona

Os MDs formam uma **arquitetura relacional**. Cada um começa com um bloco de metadados (frontmatter YAML): ID, tipo, categoria, importância, status, referências e sinônimos. O ID nunca muda, e os MDs se relacionam pelas referências.

Um princípio guia tudo: **o que é determinístico fica com scripts, e a IA fica só com o que exige julgamento.** Montar índices, atualizar status, conferir referências e montar o contexto de uma etapa são tarefas que um script faz de graça e sem errar.

![Como o método se conecta](docs/diagrama-metodo.png)

### Características: como o projeto é hoje

Tudo o que define como as coisas devem ser: regras, objetivos, riscos e ideias. Ficam organizadas por categoria e subcategoria (por exemplo, Regras › Segurança › APIs) e são sempre atualizadas, porque representam o estado atual do projeto.

### Implantações e a árvore: o que vai ser feito

Cada implantação guarda as etapas e mini-etapas de uma entrega e referencia, pelos IDs, só as características de que precisa. Cada etapa é independente e tem um critério de aceite e um teste. Ela só é concluída se o teste passar.

As implantações se organizam numa **árvore de galhos**. Cada galho é um braço do projeto (banco de dados, API, interface), ordenado por importância e prazo. A árvore mostra o status: onde parou, em qual etapa e em qual mini-etapa. Uma implantação nova não reescreve a antiga, ela se soma, como as migrations de um banco ou os commits de um código.

### Histórico, decisões e aprendizados

- **Nenhuma regra é apagada.** Uma regra antiga vira obsoleta e aponta para a que a substituiu. Quando uma implantação muda uma regra, o script aplica a mudança ao concluir e registra no histórico.
- **Toda decisão relevante vira um ADR**, com uma seção fixa para as alternativas descartadas e o motivo. É a informação que o código nunca vai mostrar.
- **Cada implantação termina com um aprendizado**: o que deu errado, o que funcionou e o que vira regra nova.

### Consolidação: o projeto aprende entre as sessões

O agente que está fazendo uma tarefa não enxerga o padrão entre as tarefas. De tempos em tempos, um script junta as evidências do período: testes que falharam (e quais falhas se repetem), aprendizados que ainda não viraram regra, regras que mudaram muitas vezes, duplicadas ou sem uso. A IA propõe mudanças numa tabela, cada uma com a evidência e a frequência. A pessoa aprova ou recusa cada linha, e só o aprovado é aplicado.

### Na prática

Uma característica e uma implantação começam assim (exemplo simplificado):

```yaml
---
id: RG-SEG-0012          # fixo, nunca muda
tipo: caracteristica
categoria: RG            # Regras
subcategoria: SEG        # Segurança
titulo: APIs
importancia: 2           # muda sem renomear nada
protegida: true          # só muda com aprovação explícita
sempre: false            # true só para invariantes globais (máx. 5)
aplica_em: [ARQ, "src/api/**"]   # entra sozinha por área ou pasta
status: ativa            # ativa | obsoleta
sinonimos: [rotas, endpoints]
---
```

```yaml
---
id: IMP-BD-0042
tipo: implantacao
galho: BD-02
escopo: ["src/db/**", "tests/db/**"]   # arquivos que o galho pode alterar
refs: [RG-SEG-0012, RG-DSG-0007, OBJ-BD-0003]
etapas:
  - id: IMP-BD-0042.1
    status: concluida
    teste: "npm test -- db/usuarios"
  - id: IMP-BD-0042.2
    status: pendente
---
```

### O pacote da etapa

Na hora de implementar uma etapa, um comando monta o contexto exato dela em três camadas:

1. **Invariantes globais** (`sempre: true`): poucas regras essenciais, como segredos ou LGPD, que entram em qualquer etapa.
2. **Regras por área** (`aplica_em`): entram sozinhas quando a etapa pertence àquela subcategoria ou quando o escopo dela cobre aquela pasta.
3. **Referências da etapa** (`refs`): os IDs exatos listados para ela.

O mesmo comando faz uma pré-checagem: cruza o título e o critério de aceite da etapa com os títulos e sinônimos das regras e aponta as que parecem relacionadas mas ficaram de fora. Ao concluir, o script ainda avisa se a etapa mexeu num arquivo coberto por uma regra que não estava no pacote. O pacote continua pequeno, sem o risco silencioso de esquecer uma regra importante.

### O ciclo de uma etapa

1. A pessoa pede em linguagem natural: "vamos continuar o banco de dados".
2. A skill encontra na árvore o galho e a próxima etapa pendente.
3. Um comando monta o pacote da etapa.
4. A IA implementa só aquilo, numa sessão limpa, dentro do escopo de arquivos do galho.
5. Um comando roda o teste da etapa. Se falhar, a etapa continua aberta, a falha fica registrada para a consolidação e a IA corrige.
6. Se passar, o mesmo comando marca a etapa como concluída e faz o commit do código junto com o MD, com o ID da etapa na mensagem.
7. O validador confere as referências, e os scripts atualizam índices e status.
8. Na última etapa da implantação, o aprendizado é registrado.
9. A próxima sessão começa limpa e sabe exatamente de onde continuar.

## Os cinco pilares

### 1. Contexto

Se uma implantação precisa de 7 MDs, só esses 7 são lidos. Numa base de 2.300 MDs com média de 1.500 tokens cada, o projeto inteiro passa de 3,4 milhões de tokens, mas uma etapa lê uns 12 mil, cerca de 0,35% da base. Isso não é só economia: encher o modelo de contexto piora a resposta. No estudo Context Rot (Chroma, 2025), os modelos responderam melhor com cerca de 300 tokens de histórico focado do que com o log inteiro de 113 mil tokens. A Anthropic chama isso de engenharia de contexto: guardar identificadores leves e carregar o dado só quando ele é necessário. É o papel dos IDs aqui.

### 2. Eficiência de custo

A cada mensagem nova, a IA recebe de novo a conversa inteira. Fazer 10 etapas na mesma sessão faz a IA processar o equivalente a 55 etapas (1 + 2 + ... + 10). Com uma etapa por sessão limpa, ela processa 10: 82% a menos. A fórmula é `economia = 1 − 2/(n + 1)`, sendo `n` o número de etapas feitas na mesma sessão. Cache e compactação reduzem a diferença na prática, mas a lógica continua: na sessão que cresce, o custo cresce mais rápido que o trabalho entregue.

Os prompts longos também somem, porque o que fazer já está escrito no MD da etapa. E os custos escondidos vão para os scripts: atualizar índices e status pela IA custaria milhares de tokens por etapa, e por script custa zero.

### 3. Escalabilidade

O projeto cresce, mas o que a IA lê em cada etapa continua do mesmo tamanho, porque índices e árvore são divididos por categoria e a IA só desce pelo caminho que importa. Cada agente trabalha num galho, em seu próprio `git worktree` e dentro do seu escopo de arquivos. Um script aponta galhos que se sobrepõem ou que mexem no mesmo contrato compartilhado (schema, tipos, especificação de API). Mudança de contrato vira uma etapa pré-requisito que entra antes (contract-first). Antes do merge, um portão de integração exige a branch principal já mesclada, valida tudo e roda os testes de integração do galho e das áreas que ele tocou.

Regra importante vira bloqueio, não pedido: o script confere o hash antes de gravar, para um agente não apagar o trabalho de outro, e regras protegidas só mudam com aprovação registrada.

### 4. Rastreabilidade

Cada commit leva o ID da etapa que o gerou, cada etapa aponta para as regras que seguiu, e cada regra tem histórico e alternativas descartadas. De qualquer linha de código, com um `git blame`, chega-se à decisão que a originou. Nada é marcado como pronto sem prova, e um validador confere todas as referências a cada MD salvo e a cada commit.

Urgências existem. Na emergência, corrige-se direto no código com um commit `hotfix:`. Depois, um script reúne esses commits e os feitos fora do fluxo, com o diff e as regras possivelmente afetadas. A IA propõe a atualização dos MDs, e a pessoa aprova. Assim a disciplina não trava quem precisa apagar fogo, e os MDs não se distanciam do código.

### 5. Portabilidade

O contexto é texto puro, versionado com o projeto, e não fica preso a nenhuma ferramenta. Os arquivos de instrução de cada IA só apontam para um `AGENTS.md` central, e todas seguem os mesmos MDs, índices e comandos. Dá para usar várias IAs no mesmo projeto, cada uma num galho, e trocar de ferramenta sem perder nada. O mesmo vale para pessoas: quem chega entende o projeto e o porquê de cada decisão sem depender de quem o construiu.

O método qualquer um pode copiar. Meses de decisões organizadas, com o porquê de cada uma, não.

## Requisitos

- Uma IA que trabalhe nos arquivos do projeto (Claude Code, Codex, Gemini CLI, Copilot, Cursor, Antigravity ou outra)
- Python 3 (testado com 3.14)
- git 2.21 ou mais novo

## Instalação

Clone o repositório na pasta de skills da sua IA. Cada ferramenta procura num lugar:

| Ferramenta | Pasta de skills (pessoal) |
|---|---|
| Codex, Gemini CLI, GitHub Copilot, Cursor e outras do padrão aberto | `~/.agents/skills/` |
| Claude Code | `~/.claude/skills/` |

```bash
# macOS e Linux: padrão aberto
git clone https://github.com/enger-ruan/metodogalhos.git ~/.agents/skills/metodogalhos
# Claude Code
git clone https://github.com/enger-ruan/metodogalhos.git ~/.claude/skills/metodogalhos
```

```powershell
# Windows (PowerShell): padrão aberto
git clone https://github.com/enger-ruan/metodogalhos.git "$env:USERPROFILE\.agents\skills\metodogalhos"
# Claude Code
git clone https://github.com/enger-ruan/metodogalhos.git "$env:USERPROFILE\.claude\skills\metodogalhos"
```

Usa mais de uma IA? Clone nas duas pastas. Para deixar a skill dentro de um projeto, para todo o time, use `.agents/skills/metodogalhos` (ou `.claude/skills/metodogalhos`) na raiz dele. As pastas lidas variam conforme a versão de cada ferramenta; na dúvida, confira a documentação dela.

Abra uma sessão nova. A skill entra sozinha quando você fala em começar um projeto, planejar arquitetura ou continuar um projeto que já tem a pasta `contexto/`. Você não precisa rodar nada à mão: a própria IA prepara cada projeto quando você pede.

**IA sem suporte a skills** (ChatGPT, Gemini no navegador, outras): rode o instalador você mesmo, como em [Usando sem skills](#usando-sem-skills). O `AGENTS.md` que ele cria guia qualquer IA. Se a ferramenta permitir anexar arquivos, mande também o `SKILL.md` e peça para ela seguir o roteiro.

Para atualizar: `git pull` dentro da pasta da skill. Depois, em cada projeto que já usa o método, peça "atualiza o método neste projeto" (ou rode `python <pasta da skill>/scripts/instalar.py .`), para trocar o `contexto/ctx.py` pela versão nova. O instalador nunca apaga nem sobrescreve o que é do projeto.

## Como usar

Você não precisa decorar comando nem formato. Fale em linguagem simples, e a skill traduz para a estrutura:

| Você diz | A skill faz |
|---|---|
| "quero começar um sistema de agendamento para clínicas" | Prepara o projeto e conduz a arquitetura inicial com você |
| "onde estamos?" | Mostra o resumo, os marcos e a próxima etapa |
| "continua" | Pega a próxima etapa, monta o pacote, implementa, roda o teste e faz o commit |
| "muda a regra X", "decidimos usar Y" | Grava a mudança e o porquê, e mostra o que já foi feito que depende disso |
| "essa regra não muda sem mim" | Protege a regra: ela só muda com a sua aprovação, registrada |
| "abre um spike para testar X" | Cria um galho leve de exploração; ao fim, promove o que ficou |
| "adia o relatório para março" | Ajusta prazos e o cronograma |
| "pode tocar o MVP" | Segue etapa por etapa e para quando um teste falha duas vezes ou falta uma decisão sua |
| "reconcilia os hotfixes" | Lê os commits de emergência e propõe a atualização dos arquivos afetados para você aprovar |
| "consolida" | Revisa o que o projeto aprendeu e propõe regras melhores, com evidência |

### Projeto novo ou em andamento

Para um projeto novo, a skill pergunta o ritmo:

- **Modo rápido** (3 fases): visão e sucesso do MVP, restrições mínimas e o primeiro galho, para já começar a codar. Depois, "expande a arquitetura" abre as fases restantes.
- **Modo completo** (10 fases): visão, escopo, restrições, qualidade, dados, arquitetura, segurança, engenharia, plano e revisão, para produtos críticos ou regulados.

Em cada fase, poucas perguntas por rodada, sempre com uma sugestão e o motivo. Cada decisão vira característica ou ADR na hora.

Num projeto em andamento, diga "organiza os MDs deste projeto nesse método". A skill faz o inventário, classifica os MDs (só pergunta o que for ambíguo), mostra uma simulação antes de mexer, migra preservando o histórico do git e depois aponta as lacunas, incluindo decisões que só existiam no código.

### Três níveis

Comece pequeno e suba de nível só quando o projeto pedir.

- **Nível 1, enxuto (projetos de semanas):** só `AGENTS.md`, `regras/`, `planos/` e `decisoes/`, sem scripts. Uma etapa por sessão, fechada com teste e commit.
- **Nível 2, estruturado (projetos de meses):** a pasta `contexto/` com IDs fixos, o script `ctx`, pacote da etapa, validação, ligação etapa ↔ commit e via expressa para hotfixes.
- **Nível 3, escala (projetos longos ou vários agentes):** galhos em paralelo em `git worktree`, cada um com seu escopo de arquivos, contratos compartilhados, portão de integração e consolidação periódica.

O Nível 1 cabe em 5 arquivos:

```text
meu-projeto/
├── AGENTS.md              # leia só a etapa e as regras; teste e commite
├── regras/
│   ├── objetivos.md       # o que o MVP precisa entregar e o que fica de fora
│   └── seguranca.md       # 5 a 10 regras inegociáveis
├── decisoes/
│   └── ADR-0001-modelo.md # escolha + alternativas descartadas e por quê
└── planos/
    └── IMP-01-mvp.md      # etapas pequenas, cada uma com critério de aceite e teste
```

Com eles, já dá para abrir uma sessão limpa dizendo "implementa a etapa IMP-01.1 de planos/IMP-01-mvp.md seguindo regras/seguranca.md" e fechar com teste e commit.

### O que vai para o seu projeto

No nível 2 ou 3, a skill cria:

```text
seu-projeto/
├── AGENTS.md              # instruções para qualquer IA (seção entre marcadores)
├── CLAUDE.md              # faz o Claude Code ler o AGENTS.md
├── .claude/settings.json  # hooks do Claude Code: travam índices e regras durante uma etapa
└── contexto/
    ├── ctx.py             # a ferramenta (python contexto/ctx.py --help)
    ├── caracteristicas/   # como o projeto é hoje
    ├── implantacoes/      # o que vai ser feito, em etapas
    ├── decisoes/          # ADRs
    ├── aprendizados/
    └── indices/           # gerado pelo ctx; não edite
```

Também configura um pre-commit do git que valida a estrutura, em qualquer IA. Com `--ferramentas`, cria o arquivo de instrução de cada uma apontando para o `AGENTS.md` (`gemini`, `cursor`, `copilot`; `codex` e `opencode` já leem o `AGENTS.md` direto). Nada do projeto é apagado.

### Usando sem skills

O instalador e o `ctx` são Python puro e funcionam sem nenhuma IA:

```bash
python <pasta da skill>/scripts/instalar.py caminho/do/projeto --ferramentas codex,cursor,gemini,copilot
python <pasta da skill>/scripts/instalar.py caminho/do/projeto --enxuto   # nível 1
```

Depois, `python contexto/ctx.py resumo`, `proxima`, `pacote <ETAPA>` e `concluir <ETAPA>` cobrem o ciclo de uma etapa. O `AGENTS.md` explica o resto para qualquer IA.

## Perguntas que sempre aparecem

**Isso não é só RAG?** Não. O RAG tradicional busca por semelhança de texto num banco vetorial e pode trazer algo parecido, mas errado. Aqui a busca é por ID e por relação: exata e previsível. O próprio criador do Claude Code contou que as primeiras versões usavam RAG e que a busca agêntica, com ferramentas simples como glob e grep, funcionou melhor.

**E se eu esquecer de referenciar uma regra importante?** O método não depende só das `refs` manuais. Invariantes entram com `sempre`, regras de área ou pasta entram sozinhas com `aplica_em`, a pré-checagem aponta regras relacionadas que ficaram de fora e o `concluir` avisa se a etapa mexeu num arquivo coberto por uma regra que não estava no pacote.

**Isso já existe?** Em partes, e isso é um bom sinal. Planejar e especificar antes de a IA implementar é spec-driven development (GitHub Spec Kit, Kiro, OpenSpec). Registrar decisões com as alternativas descartadas é o ADR. Carregar só o contexto necessário é engenharia de contexto. Transformar aprendizado em regra é compound engineering, e consolidar a memória fora da sessão é o que a Anthropic chama de dreaming. O Método Galhos junta tudo isso numa estrutura relacional, com IDs, árvore com status, histórico e scripts, que aguenta milhares de MDs e funciona com qualquer IA.

**As ferramentas de IA já não têm memória?** Têm, mas em geral guardam conversas brutas ou resumos automáticos, não conhecimento organizado e endereçável. E essa memória fica presa à ferramenta. Aqui o contexto é do projeto.

**Janelas de contexto maiores não vão tornar isso desnecessário?** Não. Janela maior não resolve o custo, que cresce com cada token lido; a qualidade, que cai com contexto demais; nem o porquê das decisões, que não está no código.

**Não dá muito trabalho manter?** O repetitivo fica com scripts: índices, status, validação, checagem de galhos e reconciliação. O que sobra é decidir e revisar. E, começando no Nível 1 ou no modo rápido, a estrutura nunca pesa mais que o projeto.

**Serve para qualquer projeto?** Na versão completa, com centenas de categorias, não: para um projeto de três dias seria exagero. Em níveis, sim. O Nível 1 serve até para projetos curtos, o modo rápido com spikes serve para produtos em descoberta, e os níveis 2 e 3 rendem quando o projeto dura meses e tem várias frentes ao mesmo tempo.

## Estrutura da skill

```text
SKILL.md            # o roteiro que a IA segue
scripts/instalar.py # instala ou atualiza o método num projeto
assets/kit/         # ctx.py, AGENTS.md e modelos dos níveis 2 e 3
assets/enxuto/      # os 5 arquivos do nível 1
references/         # formato dos MDs, migração e guias das 10 fases de arquitetura
docs/               # imagens deste README
```

## Referências

- Chroma. [Context Rot: How Increasing Input Tokens Impacts LLM Performance](https://research.trychroma.com/context-rot) (2025)
- Anthropic. [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (2025)
- Anthropic. [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) (2025)
- OfficeChai. [Claude Researcher Explains How Agentic Search Performed Better Than RAG For Code Generation](https://officechai.com/ai/claude-researcher-explains-how-agentic-search-performed-better-than-rag-for-code-generation/)
- GitHub. [Spec-driven development with AI](https://github.blog/ai-and-ml/github-copilot/spec-driven-development-with-ai-get-started-with-a-new-open-source-toolkit/) (2025)
- [OpenSpec](https://github.com/Fission-AI/openspec) · [Kiro](https://kiro.dev)
- [MADR: Markdown Architectural Decision Records](https://adr.github.io/madr/)
- Every. [Compound engineering](https://every.to/guides/compound-engineering)
- The New Stack. [Vibe coding is passé: Karpathy has a new name for the future of software](https://thenewstack.io/vibe-coding-is-passe-karpathy-has-a-new-name-for-the-future-of-software/) (2026)
- OpenAI. [Agentic AI Foundation (AGENTS.md)](https://openai.com/blog/agentic-ai-foundation)
- [Agent Skills](https://agentskills.io), o padrão aberto de skills
