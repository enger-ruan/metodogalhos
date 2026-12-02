# Método Galhos

Skill para qualquer IA que organiza projetos feitos com IA pelo **Método Galhos**: o contexto do projeto mora no projeto, em arquivos Markdown versionados, e não no chat.

Ela segue o padrão aberto de skills ([Agent Skills](https://agentskills.io), o formato `SKILL.md`), lido por Claude Code, Codex, Gemini CLI, GitHub Copilot, Cursor e outras ferramentas. Numa IA sem suporte a skills, o instalador e o `AGENTS.md` fazem o mesmo trabalho.

Em vez de explicar tudo de novo a cada conversa, o projeto guarda:

- **características**: como o projeto é hoje (regras, objetivos, riscos e ideias);
- **implantações**: o que vai ser feito, em etapas pequenas, cada uma com teste e critério de aceite;
- **decisões (ADRs)**: o que foi escolhido e as alternativas descartadas;
- **aprendizados**: o que cada entrega ensinou e virou regra.

Cada arquivo tem um ID fixo e se liga aos outros por esse ID, formando uma árvore de galhos. Um script (`ctx`) cuida de toda a parte determinística: índices, status, validação, o pacote de contexto de cada etapa, commits rastreáveis, travas de regras e a consolidação do que o projeto aprendeu. A IA conversa com você e decide junto; o script garante que nada se perde.

Assim cada sessão começa limpa, lê só o que a etapa precisa e termina com teste e commit. Qualquer IA (Claude Code, Cursor, Codex, Gemini, Copilot) segue o mesmo `AGENTS.md`.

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

Abra uma sessão nova. A skill entra sozinha quando você fala em começar um projeto, planejar arquitetura ou continuar um projeto que já tem a pasta `contexto/`.

**IA sem suporte a skills** (ChatGPT, Gemini no navegador, outras): rode o instalador você mesmo, como em [Usando sem skills](#usando-sem-skills). O `AGENTS.md` que ele cria guia qualquer IA. Se a ferramenta permitir anexar arquivos, mande também o `SKILL.md` e peça para ela seguir o roteiro.

Para atualizar: `git pull` dentro da pasta da skill. Depois, em cada projeto que já usa o método, peça "atualiza o método neste projeto" (ou rode `python <pasta da skill>/scripts/instalar.py .`), para trocar o `contexto/ctx.py` pela versão nova. O instalador nunca apaga nem sobrescreve o que é do projeto.

## Como usar

Você não precisa decorar comando nem formato. Fale em linguagem simples, e a skill traduz para a estrutura:

| Você diz | A skill faz |
|---|---|
| "quero começar um sistema de agendamento para clínicas" | Instala o método no projeto e conduz a arquitetura inicial com você |
| "onde estamos?" | Mostra o resumo, os marcos e a próxima etapa |
| "continua" | Pega a próxima etapa, monta o pacote de contexto, implementa, roda o teste e faz o commit |
| "muda a regra X", "decidimos usar Y" | Grava a mudança e o porquê, e mostra o que já foi feito que depende disso |
| "essa regra não muda sem mim" | Protege a regra: ela só muda com a sua aprovação, registrada |
| "abre um spike para testar X" | Cria um galho leve de exploração; ao fim, promove o que ficou |
| "adia o relatório para março" | Ajusta prazos e o cronograma |
| "pode tocar o MVP" | Segue etapa por etapa sozinha e para quando um teste falha duas vezes ou falta uma decisão sua |
| "reconcilia os hotfixes" | Lê os commits de emergência e propõe a atualização dos arquivos afetados para você aprovar |
| "consolida" | Revisa o que o projeto aprendeu e propõe regras melhores, com evidência |

### Três níveis

Comece pequeno e suba de nível só quando o projeto pedir.

- **Nível 1, enxuto (projetos de semanas):** só `AGENTS.md`, `regras/`, `planos/` e `decisoes/`, sem scripts. Uma etapa por sessão, fechada com teste e commit.
- **Nível 2, estruturado (projetos de meses):** a pasta `contexto/` com IDs fixos, o script `ctx`, pacote de contexto por etapa, validação, ligação etapa ↔ commit e via expressa para hotfixes.
- **Nível 3, escala (projetos longos ou vários agentes):** galhos em paralelo em `git worktree`, cada um com seu escopo de arquivos, contratos compartilhados, portão de integração antes do merge e consolidação periódica.

Para um projeto novo, a skill pergunta o ritmo: **modo rápido** (3 fases, ideal para MVP e descoberta) ou **modo completo** (10 fases de arquitetura e engenharia, para produtos críticos ou regulados). O modo rápido pode ser expandido depois.

Projeto em andamento também funciona: a skill classifica os MDs que já existem e migra para a estrutura, preservando o histórico do git.

## O que vai para o seu projeto

No nível 2 ou 3, o instalador cria:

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

## Usando sem skills

O instalador e o `ctx` são Python puro e funcionam sem nenhuma IA:

```bash
python <pasta da skill>/scripts/instalar.py caminho/do/projeto --ferramentas codex,cursor,gemini,copilot
python <pasta da skill>/scripts/instalar.py caminho/do/projeto --enxuto   # nível 1
```

Depois, `python contexto/ctx.py resumo`, `proxima`, `pacote <ETAPA>` e `concluir <ETAPA>` cobrem o ciclo de uma etapa. O `AGENTS.md` explica o resto para qualquer IA.

## Estrutura da skill

```text
SKILL.md            # o roteiro que a IA segue
scripts/instalar.py # instala ou atualiza o método num projeto
assets/kit/         # ctx.py, AGENTS.md e modelos do nível 2
assets/enxuto/      # os 5 arquivos do nível 1
references/         # formato dos MDs, migração e guias das 10 fases de arquitetura
```
