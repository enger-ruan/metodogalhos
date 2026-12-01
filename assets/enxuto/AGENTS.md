<!-- metodogalhos:inicio -->
# Como trabalhar neste projeto (Método Galhos, nível 1)

O contexto do projeto fica nestes arquivos, e não no chat. Vale para qualquer IA.

- `regras/`: o que o projeto precisa entregar e as regras que não se negociam.
- `planos/`: o que vai ser feito, em etapas pequenas, cada uma com teste e critério de aceite.
- `decisoes/`: as decisões tomadas, com as alternativas descartadas e o porquê.

Em cada sessão, faça uma etapa só:

1. Pegue a etapa que a pessoa pediu ou a primeira pendente em `planos/`.
2. Leia só essa etapa, as regras que ela cita e `regras/seguranca.md`. Não carregue pastas inteiras.
3. Implemente só o que a etapa pede.
4. Rode o teste da etapa. Se falhar, corrija. Se falhar duas vezes, pare e explique à pessoa.
5. Marque a etapa como concluída no plano e faça o commit com o ID dela na mensagem (ex.: `IMP-01.1: cria a agenda`).
6. Decisão nova vai para `decisoes/`. Regra nova ou mudada só entra com o OK da pessoa.
<!-- metodogalhos:fim -->
