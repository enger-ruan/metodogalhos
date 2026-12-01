# Fase 1: Visão e objetivos

**Objetivo:** saber qual problema o projeto resolve, para quem, como medir o sucesso e o que fica de fora. Todo o resto do projeto se mede contra isto.

## Rodadas de perguntas

**Rodada 1 (sempre):**

1. "Em uma ou duas frases: que problema isso resolve, e para quem?" Proponha uma versão a partir do que a pessoa já contou.
2. "Quem vai usar? Tem mais de um tipo de usuário?" Sugira os perfis que você deduziu, por exemplo "paciente, recepcionista, administrador".
3. "Daqui a 6 meses, o que precisa ter acontecido para você dizer que deu certo?" Ofereça 2 ou 3 metas com números.

**Rodada 2 (ritmos Padrão e Profundo):**

4. "O que este projeto *não* vai fazer, pelo menos agora?" Sugira exclusões óbvias.
5. "Quem decide, quem paga e quem vai operar o sistema no dia a dia?"
6. "Existe alguma data de negócio que não pode mudar, como lançamento, feira ou contrato?"

## Checklist do profissional

Verifique por conta própria e proponha o que faltar:

- Problema descrito sem citar solução nem tecnologia.
- Usuários principais e secundários, e os stakeholders (quem decide, paga, opera e dá suporte).
- 3 a 5 objetivos **mensuráveis**: número, prazo e como medir. "Ser rápido" não serve; "agendar em menos de 1 minuto" serve.
- Fora do escopo explícito. É o que mais evita retrabalho.
- Premissas de negócio que, se forem falsas, mudam tudo, como "clínicas aceitam pagar R$ 99 por mês".
- Datas fixas de negócio, que viram restrição na fase 3.

## O que gravar

- `OBJ-NEG`: um MD por objetivo (ou um MD "Objetivos do produto" com os itens).
  - Importância 1 nos críticos.
  - Itens com meta e forma de medir, ex.: "Paciente conclui o agendamento em ≤ 3 cliques e < 60 s (medido no funil do app)".
- `RG-NEG` "Fora do escopo": itens no formato "Não deve: ...".
- `RG-NEG` "Usuários e stakeholders": perfis, o que cada um precisa e quem decide.
- `RIS-NEG` "Premissas de negócio": "Premissa: ... (validar até AAAA-MM-DD, como: ...)".

## Fechamento

1. Resuma o problema em 1 frase, os perfis, os objetivos com metas, o que fica fora e as premissas.
2. Pergunte: "Aprova? Quer ajustar algo?"
3. Com a aprovação, rode `ctx concluir <IMP-ARQ>.1 --verificado "resumo aprovado pela pessoa"`.
