# Fase 4: Atributos de qualidade

**Objetivo:** escolher os 3 a 5 atributos de qualidade que mais importam e transformar cada um em metas medidas. São eles que decidem a arquitetura: um sistema "rápido e barato" e um "sempre no ar" têm desenhos diferentes.

## Os 9 atributos (ISO/IEC 25010:2023), para explicar à pessoa

| Atributo | Em palavras simples |
|---|---|
| Adequação funcional | Faz certo o que precisa fazer |
| Eficiência de desempenho | Responde rápido e aguenta o volume sem gastar demais |
| Compatibilidade | Convive e troca dados com outros sistemas |
| Capacidade de interação (usabilidade) | Fácil de aprender e usar, acessível |
| Confiabilidade | Fica no ar, se recupera de falhas e não perde dados |
| Segurança | Protege dados e acessos |
| Manutenibilidade | Fácil de mudar, testar e corrigir |
| Flexibilidade | Se adapta a outros ambientes e cresce (escala) |
| Proteção (safety) | Não causa dano a pessoas ou ao ambiente (sistemas críticos) |

## Rodadas de perguntas

**Rodada 1:**

1. Mostre a tabela em palavras simples e pergunte: "Quais 3 importam mais para o seu projeto?" Proponha os 3 que você deduziu das fases 1 a 3, com o porquê.

**Rodada 2:** para cada atributo escolhido, proponha números e peça confirmação.

- **Desempenho:** "Quantas pessoas usando ao mesmo tempo no pico? Quanto tempo de resposta é aceitável?" Ex.: "200 simultâneos; 95% das telas em menos de 1 s".
- **Confiabilidade:**
  - "Quanto tempo o sistema pode ficar fora do ar por mês?" Ex.: 99,5% de disponibilidade, cerca de 3,6 h por mês.
  - "Se der um problema grave, quantas horas de dados dá para perder (RPO) e em quanto tempo precisa voltar (RTO)?"
- **Usabilidade:** "Quem tem menos familiaridade com tecnologia precisa conseguir usar sozinho? Precisa de acessibilidade?" Sugira WCAG 2.2 AA.
- **Manutenibilidade:** "Isso vai ser mantido por anos ou é um experimento?"
- **Escala:** "Quanto deve crescer em 1 ano?"

## Checklist do profissional

- Top 3 a 5 atributos no máximo (regra do arc42). Os outros ficam "bons o suficiente".
- Cada atributo vira **cenário de qualidade**: estímulo, ambiente, resposta e medida. Ex.: "Com 200 usuários no horário de pico (ambiente), uma busca de horários (estímulo) retorna em < 1 s em 95% dos casos (medida)".
- Trade-offs explícitos: disponibilidade × custo, desempenho × simplicidade, segurança × usabilidade. Cada trade-off relevante vira ADR.
- RPO e RTO definidos. Eles alimentam a fase 5 (backup) e a fase 8 (operação).
- As metas viram SLOs na fase 8 e testes nas etapas.

## O que gravar

- `RG-QUA`: um MD por atributo escolhido, com os cenários como itens medidos. Importância 1 para o top 3.
- `ctx editar <ID> sinonimos=...` para termos que a pessoa usa ("rápido", "não cair").
- ADR para trade-offs decididos. Ex.: "Disponibilidade de 99,5% (não 99,9%), para manter custo baixo".
- `RIS-QUA` quando a meta depende de algo incerto, como o volume real de usuários.

## Fechamento

1. Resuma o top atributos com as metas e os trade-offs decididos.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.4 --verificado "resumo aprovado pela pessoa"`.
