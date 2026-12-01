# Fase 2: Escopo e funcionalidades

**Objetivo:** listar o que o sistema faz, separar o lançamento (MVP) do que vem depois e definir como saber que cada funcionalidade está pronta.

## Rodadas de perguntas

**Rodada 1:**

1. "Me conta, passo a passo, o que um usuário faz do começo ao fim." Proponha as jornadas que você deduziu, por exemplo "procurar horário, agendar, receber lembrete, cancelar".
2. "Destas coisas, o que é indispensável no primeiro lançamento?" Proponha uma divisão em: indispensável, importante, desejável e fica para depois.
3. "Tem algo que o administrador ou a equipe interna precisa fazer?" Sugira painel, relatórios e cadastros.

**Rodada 2 (Padrão e Profundo):**

4. "Precisa conversar com algum serviço de fora?" Sugira pagamento, e-mail, WhatsApp, calendário e mapas.
5. "Quais avisos o sistema manda, e quando?"
6. Para cada funcionalidade indispensável: "Como você saberia que está funcionando?" Proponha critérios de aceite.

## Checklist do profissional

- 3 a 7 jornadas principais, cada uma com começo, meio e fim, e com o caminho de erro: cancelar, falhar, voltar.
- Priorização MoSCoW: Must, Should, Could, Won't-now. O MVP é só o Must.
- Critérios de aceite verificáveis por funcionalidade, no formato "Dado ... quando ... então ...". Eles viram os testes das etapas na fase 9.
- Papéis de usuário e o que cada um pode fazer. O detalhe vai para a fase 7.
- Requisitos que costumam ser esquecidos: área administrativa, relatórios, exportação de dados do usuário (LGPD), notificações, busca, multi-idioma, acessibilidade, uso no celular, funcionamento offline.
- Integrações externas: quais, para quê e o que acontece se caírem. O detalhe vai para a fase 6.

## O que gravar

- `OBJ-NEG` por funcionalidade indispensável, ou agrupadas por jornada, com os critérios de aceite como itens. Ex.: "Dado um horário livre, quando o paciente confirma, então a consulta aparece na agenda da clínica em < 5 s".
- `IDE-NEG` "Para depois": os itens Should, Could e Won't-now, no formato "Ideia: ... | por quê: ... | quando reavaliar: ...".
- `RG-NEG` "Papéis de usuário": quem é quem, em alto nível.
- `RIS-NEG` para incertezas de escopo, ex.: "Premissa: recepcionistas usam computador, não celular".

## Fechamento

1. Resuma as jornadas, o MVP (indispensáveis com critérios de aceite), o que fica para depois, os papéis e as integrações citadas.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.2 --verificado "resumo aprovado pela pessoa"`.
