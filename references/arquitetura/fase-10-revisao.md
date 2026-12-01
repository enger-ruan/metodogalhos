# Fase 10: Revisão e fechamento

**Objetivo:** olhar o conjunto com a pessoa, fechar as lacunas, garantir que tudo é encontrável e liberar o início da implantação.

## Passos

1. Rode `ctx resumo` e `ctx cronograma` e apresente o projeto em uma tela, em palavras simples.
2. Abra `contexto/indices/arquitetura.md` e procure seções "Ainda não definido". Para cada uma, decida com a pessoa uma de três saídas:
   - definir agora;
   - registrar como RIS ("lacuna: ... | risco: ... | quando decidir: ...");
   - declarar fora do escopo.
3. Rode o **checklist de prontidão** (abaixo) e mostre só o que falhar.
4. Crie de 5 a 10 testes de busca em `contexto/testes-busca.json`. São perguntas reais que a pessoa faria, com os IDs esperados. Exemplos:
   - "quais as regras de segurança das APIs?" → `["RG-SEG-0003"]`
   - "por que escolhemos Postgres?" → `["ADR-0002"]`
   - "o que entra no MVP?" → `["OBJ-NEG-0002"]`

   Rode `ctx testar-busca`. Se algo falhar, melhore títulos e sinônimos (`ctx editar <ID> sinonimos=...`) até passar.
5. Rode `ctx validar` e `ctx galho checar`. Precisa terminar sem erros; trate os avisos relevantes, como órfãs, sobreposição de escopo/contratos e conflitos de prazo.
6. Revise regras transversais e protegidas:
   - Pergunte quais regras são invariantes globais (`sempre=true`, no máximo 5) ou devem entrar automaticamente por área/pasta (`aplica_em=SUB,caminho/**`) para nunca depender só de lembrar `refs`.
   - Pergunte quais regras só podem mudar com a aprovação dela (objetivos de negócio, regras legais, segurança e dados pessoais) e proteja com `ctx editar <ID> protegida=true`.
   - Cadastre contratos compartilhados com `ctx galho contratos add ...` se houver múltiplos galhos.
7. Combine a consolidação: de quanto em quanto tempo revisar o que o projeto aprendeu (padrão: a cada 5 implantações concluídas) e o que ela deve procurar. Rode `ctx consolidar --criterios` para criar `contexto/consolidacoes/criterios.md` e ajuste o arquivo com ela.
8. Com a aprovação final, rode `ctx concluir <IMP-ARQ>.10 --verificado "arquitetura inicial aprovada pela pessoa"`.
9. Registre o aprendizado da descoberta com `ctx novo aprendizado --implantacao <IMP-ARQ> --titulo "Arquitetura inicial"`. Anote o que levou mais tempo, o que ficou em aberto e o que mudaria no próximo projeto.
10. Mostre a próxima etapa (`ctx proxima`) e explique o ciclo em 3 linhas:
   - uma etapa por sessão;
   - o pacote traz o contexto da etapa;
   - o concluir testa e faz o commit.

## Checklist de prontidão

- [ ] Objetivos com metas mensuráveis (OBJ) e fora do escopo explícito.
- [ ] MVP definido, com critérios de aceite.
- [ ] Restrições registradas (RES), incluindo as legais.
- [ ] Top 3 a 5 atributos de qualidade com cenários medidos (QUA), mais RPO e RTO.
- [ ] Glossário, modelo de dados com invariantes, retenção, backup e LGPD (DAD, SEG).
- [ ] Containers, módulos e integrações com comportamento em falha (ARQ).
- [ ] Autenticação, autorização, segredos e ameaças principais com mitigação (SEG, RIS).
- [ ] Estratégia de testes, CI/CD, ambientes e alertas (TST, INF, OBS).
- [ ] ADR para cada decisão cara, com as alternativas descartadas.
- [ ] Riscos com mitigação e dono (RIS).
- [ ] Implantações do primeiro marco com etapas testáveis, galhos, prazos e dependências sem conflito.
- [ ] Regras que só a pessoa pode mudar marcadas como protegidas.
- [ ] Testes de busca passando e `ctx validar` sem erros.
