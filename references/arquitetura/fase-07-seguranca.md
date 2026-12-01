# Fase 7: Segurança e privacidade

**Objetivo:** definir quem entra, quem pode o quê, como os segredos e os dados ficam protegidos e quais ameaças são mais prováveis. Tudo como regras verificáveis, que as etapas vão seguir pelo pacote.

## Rodadas de perguntas

**Rodada 1:**

1. "Como as pessoas vão entrar: e-mail e senha, conta Google, código por SMS ou e-mail?" Sugira o mais simples e seguro para o público, por exemplo login social mais e-mail com verificação.
2. "Quem pode ver e fazer o quê?" Proponha uma tabela curta de papéis e permissões a partir da fase 2.
3. "Precisa saber quem fez cada alteração (auditoria)?" Sugira sim quando houver dados sensíveis ou dinheiro.

**Rodada 2 (Padrão e Profundo):**

4. "Algum dado precisa de proteção extra, como documentos, saúde ou pagamento?" Proponha criptografia e acesso mínimo.
5. "Se uma senha vazar ou alguém invadir, o que é o pior que pode acontecer?" Use a resposta para priorizar as ameaças.

## Checklist do profissional

**STRIDE**, por fronteira de confiança (usuário e API, API e banco, API e externos):

| Ameaça | Pergunta | Defesa típica |
|---|---|---|
| Spoofing (se passar por outro) | Dá para fingir ser outro usuário? | Autenticação forte |
| Tampering (adulterar) | Dá para alterar dados no caminho ou no banco? | TLS e validação |
| Repudiation (negar autoria) | Alguém pode negar o que fez? | Logs de auditoria |
| Information disclosure (vazar) | Algum dado aparece para quem não deveria? | Autorização e mascaramento |
| Denial of service (derrubar) | Dá para tirar o sistema do ar? | Rate limit e quotas |
| Elevation of privilege (ganhar poder) | Um usuário comum vira administrador? | Checagem no servidor e menor privilégio |

**Autenticação:**

- senhas com hash forte (argon2id ou bcrypt);
- MFA para administradores;
- sessões com expiração;
- recuperação de conta segura;
- bloqueio contra força bruta.

**Autorização:**

- negar por padrão;
- checar sempre no servidor;
- RBAC ou ABAC;
- isolamento entre clientes, se for multi-tenant.

**Segredos:** nunca no código nem no git. Ficam em variáveis de ambiente ou cofre, e são rotacionáveis.

**OWASP Top 10:**

- validar entrada e escapar saída;
- consultas parametrizadas;
- proteção CSRF e SSRF;
- cabeçalhos de segurança;
- CORS restrito;
- uploads verificados.

**OWASP ASVS**, nível alvo:

| Nível | Para quem |
|---|---|
| 1 | Básico |
| 2 | A maioria das aplicações com dados pessoais |
| 3 | Críticas |

**Dependências:** atualização e varredura de vulnerabilidades (SCA) no CI.

**Criptografia:** TLS sempre; dados sensíveis criptografados em repouso.

**Logs:** registram eventos de segurança, mas nunca senhas, tokens ou dados sensíveis.

**LGPD** (complementa a fase 5): resposta a incidente e comunicação à ANPD, encarregado (DPO), privacidade desde a concepção.

## O que gravar

- `RG-SEG` "Autenticação": cada regra verificável. Ex.: "Senhas devem usar argon2id"; "Administradores devem usar MFA".
- `RG-SEG` "Autorização e papéis": papel e o que pode, mais a regra "negar por padrão, checar no servidor".
- `RG-SEG` "Segredos e configuração".
- `RG-SEG` "Proteção das APIs": validação, rate limit, CORS, cabeçalhos, nível ASVS alvo.
- `RG-SEG` "Auditoria e logs de segurança".
- `RIS-SEG` "Ameaças principais (STRIDE)": "Risco: ... | probabilidade | impacto | mitigação | dono".
- ADR "Provedor ou estratégia de autenticação", com as alternativas descartadas.

## Fechamento

1. Resuma o login, os papéis, as principais regras, as 3 maiores ameaças com mitigação e o nível ASVS.
2. Peça a aprovação.
3. Rode `ctx concluir <IMP-ARQ>.7 --verificado "resumo aprovado pela pessoa"`.
