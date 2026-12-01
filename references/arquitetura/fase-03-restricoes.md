# Fase 3: Restrições

**Objetivo:** levantar o que *não* está em discussão: prazo, orçamento, pessoas, tecnologias obrigatórias, hospedagem e leis. Restrições limitam as opções das fases seguintes. Descobri-las tarde é o que mais custa.

## Rodadas de perguntas

**Rodada 1:**

1. "Qual o prazo do primeiro lançamento, e quanto dá para gastar por mês com servidores e serviços?" Sugira uma faixa realista para o que foi descrito.
2. "Quem vai desenvolver: só você com IA, ou um time? Quanto tempo por semana?"
3. "Tem alguma tecnologia que precisa ser usada, ou que você já domina e prefere?" Sugira a stack que melhor combina com a equipe.

**Rodada 2:**

4. "Onde isso vai rodar: na nuvem, num servidor próprio, nas lojas de aplicativo?"
5. "Lida com dados de saúde, financeiros, de crianças, ou com algum setor regulado?" Explique a LGPD em uma frase.
6. "Precisa conversar com algum sistema que já existe e não pode mudar?"

## Checklist do profissional (categorias do arc42)

- **Técnicas:** linguagem e framework obrigatórios, sistemas legados, integrações fixas, navegadores e dispositivos suportados.
- **Organizacionais:** tamanho e experiência da equipe, orçamento (dev e operação), prazo, processo (quem aprova o quê), dependência de terceiros.
- **Legais e regulatórias:**
  - LGPD: dados pessoais e sensíveis.
  - Setor: saúde (CFM, ANVISA), financeiro (BACEN, PCI-DSS se houver cartão), contratos e SLA com clientes.
- **Operacionais:** horário de suporte, quem atende incidentes, idioma, fuso.
- **Convenções:** padrões de código ou de documentação que a empresa já usa.

Toda restrição tem fonte e motivo. Uma restrição falsa ("tem que ser microsserviços") deve ser questionada com delicadeza, mostrando o custo.

## O que gravar

- `RG-RES`: um MD por grupo (técnicas, organizacionais, legais, operacionais), com itens como "Deve usar ... porque ...". Importância 1 para as inegociáveis.
- `ctx editar` em implantações ou marcos já existentes, se a fase revelar uma data fixa.
- ADR quando uma restrição já é uma decisão. Ex.: "ADR: Usar Python/Django porque a equipe domina", com as alternativas descartadas e o custo de cada uma.
- `RIS-RES` para tensões, ex.: "Risco: prazo de 8 semanas com 1 pessoa | probabilidade: alta | impacto: alto | mitigação: MVP mínimo e cortes definidos na fase 9".

## Fechamento

1. Resuma prazo, orçamento, equipe, stack, hospedagem e leis, e as tensões identificadas.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.3 --verificado "resumo aprovado pela pessoa"`.
