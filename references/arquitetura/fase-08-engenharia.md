# Fase 8: Engenharia e operação (testes, entrega, observabilidade)

**Objetivo:** definir como o código prova que funciona, como vai para o ar sem susto e como se descobre um problema antes do usuário. É isso que torna a implantação "quase automática" confiável: cada etapa tem teste, e o CI barra o que quebra.

## Rodadas de perguntas

**Rodada 1:**

1. "Para não quebrar o que já funciona, sugiro testes automáticos em toda etapa e um robô (CI) que roda os testes a cada mudança. Pode ser?" Explique a pirâmide de testes em uma frase: muitos testes pequenos, alguns de integração, poucos de ponta a ponta.
2. "Quantos ambientes você quer?" Sugira desenvolvimento, homologação (para testar antes) e produção.
3. "Como você quer saber que algo deu errado em produção: e-mail, WhatsApp, painel?"

**Rodada 2:**

4. "A publicação pode ser automática quando os testes passam, ou você prefere apertar um botão?"
5. "Se uma versão nova der problema, sugiro conseguir voltar para a anterior em poucos minutos. Isso é importante pra você?"

## Checklist do profissional

**Testes:**

- **Pirâmide:** unidade (regras de negócio, invariantes da fase 5), integração (banco e APIs), contrato (integrações externas), ponta a ponta (só as jornadas críticas da fase 2).
- Os critérios de aceite (fase 2) e os cenários de qualidade (fase 4) viram testes.
- Cada etapa de implantação tem um `teste` executável. Esse comando é o que o `ctx concluir` roda.
- Dados de teste e fixtures; sem dados reais de produção.

**Padrões de código:**

- linter e formatador automáticos;
- convenção de nomes;
- estrutura de pastas por módulo (fase 6);
- revisão de código, mesmo que feita por IA mais pessoa;
- mensagem de commit com `Etapa:` (o ctx faz).

**CI:** a cada push, rodar lint, testes, `python contexto/ctx.py validar`, varredura de dependências (fase 7) e build.

**CD:**

- deploy automatizado e repetível;
- migrações de banco aplicadas no deploy;
- rollback rápido;
- deploy gradual ou feature flags quando o risco justificar.

**Ambientes e configuração (12-factor):** configuração em variáveis de ambiente; o mesmo artefato em todos os ambientes; ambientes descartáveis.

**Observabilidade:**

- logs estruturados (JSON) com ID de requisição;
- métricas RED (taxa, erros, duração) para APIs e USE (uso, saturação, erros) para infraestrutura;
- traces se houver vários serviços;
- **alertas acionáveis** ligados aos SLOs da fase 4, com poucos alarmes falsos;
- painel simples.

**Operação:**

- backup com restauração testada (fase 5);
- runbook curto para incidentes comuns;
- quem é avisado e como;
- revisão pós-incidente sem culpados.

**Métricas DORA, como bússola:** frequência de deploy, lead time, taxa de falha de mudanças e tempo para restaurar.

## O que gravar

- `RG-TST` "Estratégia de testes":
  - o que cada nível cobre;
  - o comando padrão de testes (ex.: `pytest -q`);
  - a regra "toda etapa tem teste executável".
- `RG-TST` ou `RG-ARQ` "Padrões de código": linter, formatador, estrutura e convenções.
- `RG-INF` "Ambientes e configuração".
- `RG-INF` "Pipeline de entrega (CI/CD)": passos, quando publica, como volta.
- `RG-OBS` "Logs, métricas e alertas": o que registrar, quais SLOs, quem é avisado.
- `RG-INF` "Operação e incidentes": backup, runbook, contatos.
- ADRs: ferramenta de CI, hospedagem e deploy, ferramenta de observabilidade, sempre com as alternativas.
- Se a pessoa usar skills para procedimentos repetidos (ex.: "criar endpoint com teste"), ligue a skill ao MD com `ctx editar <ID> skills=<nome>`.

## Fechamento

1. Resuma a estratégia de testes, os ambientes, como publica e volta, o que é monitorado e quem é avisado.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.8 --verificado "resumo aprovado pela pessoa"`.
