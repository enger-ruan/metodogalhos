# Entrar em um projeto em andamento

O objetivo é organizar, junto com a pessoa, tudo o que o projeto já tem no padrão do método, sem perder nada e sem gastar tokens à toa. Nada é apagado: o que sai vai para `contexto/arquivo/`, e com git os arquivos são movidos com `git mv`, preservando o histórico.

## 0. Combine o plano em palavras simples

Explique em 3 ou 4 linhas o que vai acontecer, por exemplo: "vou fazer um inventário dos seus MDs, propor como agrupar, você aprova, eu simulo e só então mudo os arquivos, em um branch separado". Peça o OK antes de começar.

## 1. Segurança

- **Projeto fora do git:** sugira `git init` e um commit inicial antes de tudo. Sem git, a migração copia os arquivos em vez de mover.
- **Antes de mexer:** `git status` precisa estar limpo. Depois rode `git switch -c organiza-contexto`.

## 2. Instale e faça o inventário

```
python "<pasta da skill>/scripts/instalar.py" .
python contexto/ctx.py migrar inventario
```

Leia `contexto/migracao/inventario.md`, que traz o resumo por pasta e o total de tokens. Não leia o JSON inteiro. Arquivos padrão da raiz, como README e CHANGELOG, já vêm marcados como "manter".

## 3. Proponha as subcategorias

- Parta das subcategorias padrão (NEG, RES, ARQ, DAD, QUA, SEG, INF, OBS, TST, UX).
- Use os nomes de pastas e títulos do inventário para sugerir as que faltam. Exemplos: "PAG Pagamentos", "AGE Agenda".
- Mostre a proposta em uma lista curta e cadastre o que for aprovado com `ctx subcategoria add COD "Nome" --sinonimos a,b`.
- Se o ctx recusar por ser parecida com outra, use a existente.

## 4. Classifique em lotes

```
python contexto/ctx.py migrar lote --tamanho 30
```

O lote mostra título, seções, checklist, links e uma prévia de cada arquivo, em cerca de 60 a 100 tokens por arquivo. Decida pela prévia e só abra o arquivo quando ela não bastar.

| O arquivo contém | Classifique como |
|---|---|
| Regras, padrões, convenções, guias de estilo, "deve/não deve" | `caracteristica`, categoria RG |
| Objetivos, requisitos, metas, critérios de aceite | `caracteristica`, OBJ |
| Ideias, propostas, brainstorm, opções ainda não decididas | `caracteristica`, IDE |
| Riscos, premissas, dúvidas em aberto | `caracteristica`, RIS |
| Planos, roadmaps, TODOs, checklists, tarefas, sprints | `implantacao` (os checklists viram etapas) |
| "Por que escolhemos", comparações com decisão tomada, RFC aprovada | `decisao` |
| Regras e tarefas misturadas | `dividir`, por seção `##` |
| README, CHANGELOG, licença, docs para usuário final, docs geradas | `manter` |
| Rascunho morto, duplicado ou obsoleto | `arquivar` |

Grave cada lote num JSON temporário e importe com `python contexto/ctx.py migrar classificar --de-arquivo lote.json`:

```json
[
 {"origem": "docs/seguranca.md", "acao": "converter", "tipo": "caracteristica",
  "categoria": "RG", "subcategoria": "SEG", "titulo": "Proteção das rotas", "importancia": 1},
 {"origem": "docs/roadmap.md", "acao": "converter", "tipo": "implantacao", "subcategoria": "ARQ",
  "titulo": "MVP da loja", "galho": "BACK-01", "marco": "MVP", "importancia": 1},
 {"origem": "docs/por-que-postgres.md", "acao": "converter", "tipo": "decisao", "titulo": "Usar Postgres", "subcategoria": "DAD"},
 {"origem": "docs/tela.md", "acao": "dividir", "partes": [
   {"tipo": "caracteristica", "categoria": "RG", "subcategoria": "UX", "titulo": "Regras da tela de produtos", "secoes": ["Regras de UI"]},
   {"tipo": "implantacao", "subcategoria": "UX", "titulo": "Tela de produtos", "secoes": ["Tarefas"]}]},
 {"origem": "docs/rascunho.md", "acao": "arquivar"},
 {"origem": "docs/api-publica.md", "acao": "manter"}
]
```

**Regras do JSON:**

- **Títulos:** claros e descritivos, nunca o nome do arquivo.
- **Importância:** de 1 (crítica) a 5.
- **Campos opcionais da implantação:** `galho`, `marco`, `prazo`, `refs` (caminhos de arquivo ou IDs) e `etapas` (lista de `{"titulo", "status", "teste"}`). Sem `etapas`, os checklists `- [ ]` e `- [x]` do arquivo viram etapas.
- **`dividir`:** cada seção `##` do arquivo precisa estar em alguma parte.

**Com a pessoa:**

- Depois de cada lote, mostre um resumo, por exemplo: "12 regras, 5 implantações, 2 decisões, 3 arquivados".
- Pergunte só o que for ambíguo.
- Regras que ela aprovar uma vez valem para os próximos lotes. Exemplo: "tudo em docs/api vira RG-ARQ".

**Projetos grandes** (centenas ou milhares de MDs):

- Vá pasta por pasta.
- O progresso fica salvo em `contexto/migracao/plano.json` e `ctx migrar pendentes` mostra quanto falta.
- Divida o trabalho em várias sessões. Cada sessão começa pelo `ctx migrar pendentes`.

## 5. Simule, confirme e aplique

```
python contexto/ctx.py migrar aplicar --simular
python contexto/ctx.py migrar aplicar
```

A simulação mostra o que vai para onde. Mostre o resumo à pessoa e aplique só depois do OK.

**O que a aplicação faz:**

- Gera os IDs.
- Move os arquivos com `git mv` e grava o frontmatter, com o campo `origem` para rastrear de onde cada um veio.
- Transforma checklists em etapas. Itens recuados viram mini-etapas da etapa acima.
- Divide os arquivos mistos.
- Deduz `refs` a partir dos links entre os MDs.
- Reescreve os links de todo o projeto.
- Grava `contexto/migracao/mapa.json` (de onde para onde) e `relatorio.md`.
- Faz dois commits: o primeiro só move os arquivos, para o git reconhecer as renomeações e preservar o histórico (`git log --follow`); o segundo grava metadados, links e índices. Com erro de validação, o segundo commit fica para depois da correção.

## 6. Valide e ligue as pontas

1. Rode `python contexto/ctx.py validar`. Os erros costumam ser refs e se resolvem com `ctx editar`.
2. Olhe os avisos de "órfãs". Ligue as implantações às regras que elas usam com `ctx editar IMP-... refs=...`.
3. Não reescreva todas as características de uma vez. Quando tocar numa delas, organize o "## Conteúdo" em bullets verificáveis.

## 7. Diagnóstico de arquitetura com a pessoa

Rode `python contexto/ctx.py descoberta --iniciar --existente`. As 10 fases viram diagnóstico. Para cada fase:

1. **Veja o que já existe:** `ctx buscar`, e as seções "Ainda não definido" em `contexto/indices/arquitetura.md`.
2. **Ache as decisões implícitas no código:**
   - stack: package.json, pyproject, go.mod, pom.xml;
   - banco: configs, migrations, ORM;
   - CI: `.github/workflows`;
   - testes: pasta tests e a configuração de cobertura;
   - deploy: Dockerfile, infra as code;
   - segurança: middleware de autenticação.
   Proponha cada uma como ADR, com o texto "decisão já existente no código, registrada em AAAA-MM-DD".
3. **Confirme com a pessoa** e preencha só as lacunas, usando o guia da fase em `references/arquitetura/`.
4. **Feche a fase** com `ctx concluir IMP-ARQ-000N.K --verificado "diagnóstico revisado com a pessoa"`.

Projeto com código e quase nenhum MD: pule direto para este diagnóstico depois de instalar o kit.

## 8. Feche

1. Confirme que os commits da migração foram feitos (`git log --oneline`). Se ainda houver mudanças, rode `git add -A` e `git commit -m "Organiza o contexto no método"`.
2. A pessoa revisa o branch e faz o merge.
3. Mostre `ctx resumo` e a próxima etapa.
