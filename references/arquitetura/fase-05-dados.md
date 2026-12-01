# Fase 5: Domínio e dados

**Objetivo:** entender as "coisas" do negócio e como os dados nascem, são guardados, transformados, entregues e descartados, com privacidade desde o início. Erro de modelo de dados é dos mais caros de corrigir.

## Rodadas de perguntas

**Rodada 1:**

1. "Quais são as principais 'coisas' que o sistema guarda?" Proponha a lista de entidades e relações que você deduziu, por exemplo "Clínica tem Profissionais; Paciente marca Consulta com um Profissional".
2. "Que palavras do seu negócio têm significado especial?" Proponha um glossário curto.
3. "Quais desses dados são pessoais ou sensíveis?" Explique: pessoais identificam alguém; sensíveis incluem saúde, biometria, religião e similares.

**Rodada 2:**

4. "De onde vêm os dados: digitados pelo usuário, importados de planilha, de outro sistema?"
5. "Quanto tempo precisamos guardar cada coisa? O que acontece quando alguém pede para apagar a conta?"
6. "Vai precisar de relatórios ou análises? Para quem, e com que frequência?"
7. "Quanto volume você espera: quantos registros por dia ou mês?"

## Checklist do profissional

**Engenharia de software:**

- Glossário (linguagem ubíqua do DDD): o mesmo termo no código, na tela e na conversa.
- Entidades, relações, cardinalidades e **invariantes** (regras que nunca podem ser quebradas, ex.: "duas consultas não ocupam o mesmo horário do mesmo profissional").
- Dono de cada dado: quem cria, quem altera, quem pode ver.
- Consistência: onde precisa de transação (forte) e onde pode ser eventual.
- Migrações de esquema versionadas e reversíveis. Nada de alterar banco à mão.
- Exclusão: física ou lógica (soft delete), considerando a LGPD.

**Ciclo de vida de dados (Reis e Housley):**

- **Geração:** quais sistemas e pessoas produzem os dados.
- **Armazenamento:** que tipo de banco, volume e crescimento.
- **Ingestão:** manual, API, importação; em lote ou em tempo real.
- **Transformação:** limpeza, validação, agregações.
- **Entrega:** telas, relatórios, BI, exportações, ML.
- **Bases transversais:**
  - segurança;
  - gestão de dados (qualidade, catálogo, linhagem);
  - DataOps (testes de dados, monitoramento);
  - orquestração (agendamentos);
  - custo.

**Privacidade (LGPD):**

- Base legal de cada tratamento.
- Minimização: só o necessário.
- Consentimento quando aplicável.
- Direitos do titular: acesso, correção, portabilidade, exclusão.
- Retenção e descarte.
- Anonimização ou pseudonimização para análises.
- Registro das operações de tratamento.
- Plano de incidente.

**Backup:** frequência derivada do RPO da fase 4; restauração **testada**; cópia fora do ambiente principal.

**Se o projeto for de dados** (pipelines, BI, ML), cubra também:

- lote ou streaming;
- ferramenta de orquestração;
- contratos de dados com as fontes;
- testes de qualidade de dados (nulos, unicidade, faixas);
- linhagem;
- camadas (bruto, tratado, entrega);
- custo por consulta.

## O que gravar

- `RG-NEG` "Glossário": um item por termo, "Termo: definição".
- `RG-DAD` "Modelo de dados":
  - Itens com as entidades, as relações e as invariantes.
  - Opcional: diagrama `mermaid erDiagram` na seção Contexto.
- `RG-DAD` "Ciclo de vida e retenção": origem, transformações, entrega e prazo de retenção por tipo de dado.
- `RG-DAD` "Backup e recuperação": frequência, RPO, RTO e teste de restauração.
- `RG-SEG` "Dados pessoais e LGPD": inventário de dados pessoais, base legal, direitos do titular e anonimização.
- ADR "Banco de dados principal". Ex.: PostgreSQL × MySQL × MongoDB × SQLite, com critérios (transações, volume, equipe, custo) e as descartadas.
- `RIS-DAD` para incertezas de volume ou de qualidade das fontes.

## Fechamento

1. Resuma o glossário, as entidades e invariantes, a origem e o destino dos dados, a retenção, a LGPD, o backup e o banco escolhido.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.5 --verificado "resumo aprovado pela pessoa"`.
