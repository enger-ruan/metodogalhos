#!/usr/bin/env python3
"""ctx: ferramenta do Método Galhos.

Tudo o que é determinístico no método (IDs, índices, árvore, status, validação,
pacote da etapa, conclusão com commit, impacto, auditoria, migração, consolidação) fica aqui.
A IA decide; o ctx executa.

Uso:  python contexto/ctx.py <comando> [opções]
Ajuda: python contexto/ctx.py --help   |   python contexto/ctx.py <comando> --help

Requer apenas Python 3.8+ (biblioteca padrão) e, para rastreabilidade, git.
"""
import argparse
import datetime
import difflib
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

VERSAO = "2.2"
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
CTX = AQUI
CAR = CTX / "caracteristicas"
IMP = CTX / "implantacoes"
DEC = CTX / "decisoes"
APR = CTX / "aprendizados"
IDX = CTX / "indices"
ARQ = CTX / "arquivo"
MIG = CTX / "migracao"
MOD = CTX / "modelos"
REC = CTX / "reconciliacoes"
REGISTRO = CTX / "categorias.json"
TESTES_BUSCA = CTX / "testes-busca.json"
HOJE = datetime.date.today().isoformat()
MAX_SEMPRE = 5

PASTA_DO_TIPO = {"caracteristica": CAR, "implantacao": IMP, "decisao": DEC, "aprendizado": APR}
STATUS = {
    "caracteristica": {"ativa", "obsoleta"},
    "implantacao": {"pendente", "em_andamento", "concluida", "bloqueada"},
    "decisao": {"proposta", "aceita", "rejeitada", "substituida"},
    "aprendizado": {"registrado", "virou_regra", "descartado"},
}
STATUS_ETAPA = {"pendente", "em_andamento", "concluida", "bloqueada"}
OBRIGATORIOS = {
    "caracteristica": ["id", "tipo", "categoria", "subcategoria", "titulo", "importancia", "status"],
    "implantacao": ["id", "tipo", "subcategoria", "titulo", "galho", "importancia", "status"],
    "decisao": ["id", "tipo", "titulo", "status"],
    "aprendizado": ["id", "tipo", "titulo", "implantacao", "status"],
}
COD = r"[A-Z][A-Z0-9]{1,4}"
RE_ID = {
    "caracteristica": re.compile(rf"^({COD})-({COD})-(\d{{4}})$"),
    "implantacao": re.compile(rf"^IMP-({COD})-(\d{{4}})$"),
    "decisao": re.compile(r"^ADR-(\d{4})$"),
    "aprendizado": re.compile(r"^APR-(\d{4})$"),
}
RE_DELTA = re.compile(
    rf"^\s*[-*]\s+(\[aplicada [0-9-]+\]\s+)?({COD}-{COD}-\d{{4}})\s+(ADICIONAR|REMOVER)\s*:\s*(.+?)\s*$"
)
RE_ETAPA_ID = re.compile(rf"^(IMP-{COD}-\d{{4}})\.(\d+)(?:\.(\d+))?$")
ESTADO = CTX / ".estado" / "ativas.json"
VALIDADE_ATIVA_HORAS = 24
FALHAS = CTX / ".estado" / "falhas.jsonl"
CONS = CTX / "consolidacoes"
CRITERIOS = CONS / "criterios.md"
CONSOLIDAR_A_CADA = 5


def chave_etapa(eid):
    m = RE_ETAPA_ID.match(str(eid or ""))
    return (int(m.group(2)), int(m.group(3) or 0)) if m else (99999, 99999)


def pai_etapa(eid):
    """IMP-XX-0001.2.1 -> IMP-XX-0001.2 (mini-etapa); etapa normal -> None."""
    m = RE_ETAPA_ID.match(str(eid or ""))
    return f"{m.group(1)}.{m.group(2)}" if m and m.group(3) else None


def imp_da_etapa(eid):
    m = RE_ETAPA_ID.match(str(eid or ""))
    return m.group(1) if m else None


def ler_ativas():
    """Etapas em andamento (marcadas pelo ctx pacote). Entradas com mais de 24 h são ignoradas."""
    try:
        dados = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    except Exception:
        dados = {}
    agora = datetime.datetime.now()
    validas = {}
    for k, v in dados.items():
        try:
            ini = datetime.datetime.fromisoformat(str(v.get("inicio")))
        except Exception:
            continue
        if (agora - ini).total_seconds() <= VALIDADE_ATIVA_HORAS * 3600:
            validas[k] = v
    return validas


def salvar_ativas(dados):
    if dados:
        escrever(ESTADO, json.dumps(dados, ensure_ascii=False, indent=1) + "\n")
    elif ESTADO.exists():
        ESTADO.unlink()


def travando():
    """Etapas de implantação (fora da arquitetura inicial) em andamento travam as características."""
    return {k: v for k, v in ler_ativas().items() if not v.get("descoberta")}


def checar_trava(doc, forcar=False):
    if doc is not None and doc.tipo == "caracteristica" and not forcar:
        t = travando()
        if t:
            falhar(f"características travadas durante a etapa {', '.join(sorted(t))}. Durante uma implantação, "
                   "mudanças em regras vão em 'Mudanças em características' da implantação (o ctx aplica ao concluir). "
                   "Se a etapa já terminou: ctx etapa liberar. Para forçar: --forcar")


def protegida(doc):
    return doc is not None and doc.tipo == "caracteristica" and doc.meta.get("protegida") is True


def checar_protegida(doc, aprovado):
    if protegida(doc) and not (aprovado or "").strip():
        falhar(f"{doc.id} é protegida: só muda com aprovação explícita da pessoa. Mostre a mudança, peça a aprovação "
               "e repita o comando com --aprovado \"quem aprovou e o quê\" (fica registrado no histórico).")


RESERVADOS = {"IMP", "ADR", "APR"}
EDITAVEIS = {
    "caracteristica": {"titulo", "importancia", "sinonimos", "refs", "skills", "tema", "protegida", "sempre", "aplica_em"},
    "implantacao": {"titulo", "importancia", "galho", "prazo", "marco", "depende_de", "refs", "skills", "status", "escopo", "spike", "teste_integracao"},
    "decisao": {"titulo", "status", "subcategoria", "refs"},
    "aprendizado": {"titulo", "status", "vira_regra", "refs"},
}
CAMPOS_LISTA = {"sinonimos", "refs", "skills", "depende_de", "vira_regra", "aplica_em", "escopo"}
CAMPOS_BOOL = {"protegida", "sempre", "spike"}
FASES = [
    ("Visão e objetivos", "fase-01-visao"),
    ("Escopo e funcionalidades", "fase-02-escopo"),
    ("Restrições", "fase-03-restricoes"),
    ("Atributos de qualidade", "fase-04-qualidade"),
    ("Domínio e dados", "fase-05-dados"),
    ("Arquitetura da solução", "fase-06-arquitetura"),
    ("Segurança e privacidade", "fase-07-seguranca"),
    ("Engenharia e operação: testes, entrega e observabilidade", "fase-08-engenharia"),
    ("Riscos, plano e cronograma", "fase-09-plano"),
    ("Revisão e fechamento", "fase-10-revisao"),
]
FASES_RAPIDAS = [
    ("Visão, problema e sucesso do MVP", "fase-01-visao"),
    ("Restrições, invariantes e stack mínima", "fase-03-restricoes"),
    ("Plano do primeiro galho (MVP)", "fase-09-plano"),
]
SECOES_ARQUITETURA = [
    ("1. Objetivos", lambda c, s: c == "OBJ"),
    ("2. Restrições", lambda c, s: s == "RES"),
    ("3. Contexto e escopo", lambda c, s: s == "NEG"),
    ("5. Solução: componentes, integrações e interface", lambda c, s: s in ("ARQ", "UX")),
    ("6. Dados", lambda c, s: s == "DAD"),
    ("7. Qualidade", lambda c, s: s == "QUA"),
    ("8. Segurança e privacidade", lambda c, s: s == "SEG"),
    ("9. Infraestrutura, entrega e observabilidade", lambda c, s: s in ("INF", "OBS")),
    ("10. Testes", lambda c, s: s == "TST"),
    ("11. Riscos e premissas", lambda c, s: c == "RIS"),
    ("12. Ideias em aberto", lambda c, s: c == "IDE"),
]


def skill_existe(nome):
    for base in (RAIZ / ".claude" / "skills", RAIZ / ".agents" / "skills", RAIZ / "skills",
                 Path.home() / ".claude" / "skills", Path.home() / ".agents" / "skills"):
        if (base / nome / "SKILL.md").exists():
            return base / nome
    return None


def achar_ciclo(grafo):
    cor, pilha = {}, []

    def visita(n):
        cor[n] = 1
        pilha.append(n)
        for m in grafo.get(n, []):
            if m not in grafo:
                continue
            if cor.get(m) == 1:
                return pilha[pilha.index(m):] + [m]
            if cor.get(m) is None:
                r = visita(m)
                if r:
                    return r
        cor[n] = 2
        pilha.pop()
        return None

    for n in list(grafo):
        if cor.get(n) is None:
            r = visita(n)
            if r:
                return r
    return None


def falhar(msg, codigo=1):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(codigo)


# ---------------------------------------------------------------- texto e arquivos

def ler(path):
    texto = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def escrever(path, texto, crlf=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
        f.write(texto)


def escrever_se_mudou(path, texto):
    path = Path(path)
    if path.exists() and ler(path) == texto:
        return False
    escrever(path, texto)
    return True


def rel(p):
    p = Path(p).resolve()
    try:
        return p.relative_to(RAIZ).as_posix()
    except ValueError:
        return p.as_posix()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def slug(s, n=50):
    return norm(s).replace(" ", "-")[:n].strip("-") or "sem-titulo"


def lista_csv(s):
    if not s:
        return []
    return [x.strip() for x in str(s).split(",") if x.strip()]


# ---------------------------------------------------------------- caminhos, escopo e aplica_em

def _norm_caminho(p):
    s = str(p or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.rstrip("/")


def _padrao_arquivo(token):
    s = str(token or "").strip()
    if not s or s.lower().startswith("galho:"):
        return False
    return any(ch in s for ch in ("/", "\\", "*", "?", "."))


@functools.lru_cache(maxsize=None)
def _glob_re(padrao):
    p = _norm_caminho(padrao)
    if "/" not in p:
        # padrão sem barra (ex.: *.sql) vale em qualquer pasta, como no .gitignore
        p = "**/" + p
    if p.endswith("/**") and not any(ch in p[:-3] for ch in "*?"):
        base = re.escape(p[:-3])
        return re.compile(rf"^{base}(?:/.*)?$")
    out, i, n = ["^"], 0, len(p)
    while i < n:
        if p[i:i + 4] == "/**/":
            out.append("(?:/.+/|/)")
            i += 4
        elif p[i:i + 3] == "**/":
            out.append("(?:.*/)?")
            i += 3
        elif p[i:i + 2] == "**":
            out.append(".*")
            i += 2
        elif p[i] == "*":
            out.append("[^/]*")
            i += 1
        elif p[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(p[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def _casa_caminho(caminho, padrao):
    c = _norm_caminho(caminho)
    p = _norm_caminho(padrao)
    if not c or not p:
        return False
    if "*" not in p and "?" not in p:
        return c == p or c.startswith(p + "/")
    return bool(_glob_re(p).match(c))


def _prefixo_literal(padrao):
    p = _norm_caminho(padrao)
    partes = []
    for seg in p.split("/"):
        if any(ch in seg for ch in ("*", "?")):
            break
        partes.append(seg)
    return "/".join(partes)


def _escopos_sobrepoem(p1, p2):
    a, b = _norm_caminho(p1), _norm_caminho(p2)
    if not a or not b:
        return False
    if a == b or _casa_caminho(a, b) or _casa_caminho(b, a):
        return True
    pa, pb = _prefixo_literal(a), _prefixo_literal(b)
    if not pa or not pb:
        # coringa no início (ex.: **/*.sql, *.sql) pode cair em qualquer pasta: assume sobreposição
        return True
    if pa == pb or pa.startswith(pb + "/") or pb.startswith(pa + "/"):
        # confere se ambos são arquivos diferentes no mesmo diretório sem coringa
        if ("*" not in a and "?" not in a and "*" not in b and "?" not in b and a != b
                and not a.startswith(b + "/") and not b.startswith(a + "/")):
            return False
        return True
    return False


_ARQUIVOS_DO_PROJETO = None


def _arquivos_do_projeto():
    """Arquivos rastreados e novos (fora do .gitignore), lidos uma vez por execução."""
    global _ARQUIVOS_DO_PROJETO
    if _ARQUIVOS_DO_PROJETO is None:
        code, out = git("-c", "core.quotepath=off", "ls-files", "--cached", "--others", "--exclude-standard")
        _ARQUIVOS_DO_PROJETO = [l.strip() for l in out.splitlines() if l.strip()] if code == 0 else []
    return _ARQUIVOS_DO_PROJETO


@functools.lru_cache(maxsize=None)
def _arquivos_no_escopo(escopo):
    return tuple(f for f in _arquivos_do_projeto() if _casa_caminho(f, escopo))


@functools.lru_cache(maxsize=None)
def _escopo_toca(escopo, padrao):
    """O escopo de uma implantação alcança o padrão de um aplica_em ou de um contrato?

    Com prefixo literal dos dois lados, compara os padrões. Padrão que começa com coringa (ex.: *.sql) pode cair em
    qualquer pasta: vale se o escopo já tem arquivo que case com ele, ou, por precaução, se o escopo ainda está vazio.
    Assim uma regra de *.sql entra no galho do banco, mas não no da interface."""
    if _prefixo_literal(escopo) and _prefixo_literal(padrao):
        return _escopos_sobrepoem(escopo, padrao)
    if _casa_caminho(escopo, padrao) or _casa_caminho(padrao, escopo):
        return True
    arquivos = _arquivos_no_escopo(escopo)
    return not arquivos or any(_casa_caminho(f, padrao) for f in arquivos)


def _escopo_efetivo(d, etapa=None):
    if etapa and isinstance(etapa.get("escopo"), list) and etapa.get("escopo"):
        return [str(x) for x in etapa.get("escopo") if str(x).strip()]
    if etapa and pai_etapa(etapa.get("id")):
        pe = next((x for x in d.etapas() if str(x.get("id")) == pai_etapa(etapa.get("id"))), None)
        if pe and isinstance(pe.get("escopo"), list) and pe.get("escopo"):
            return [str(x) for x in pe.get("escopo") if str(x).strip()]
    esc = d.meta.get("escopo") or []
    return [str(x) for x in esc if str(x).strip()] if isinstance(esc, list) else []


def regra_aplica_em(car, imp, etapa=None):
    """Retorna o motivo se a característica ativa se aplica automaticamente à implantação/etapa, ou None."""
    if car.tipo != "caracteristica" or car.meta.get("status") != "ativa":
        return None
    if imp.tipo != "implantacao" or imp.meta.get("descoberta"):
        return None
    if car.meta.get("sempre") is True:
        return "sempre"
    if imp.meta.get("spike") is True:
        return None
    regras = car.meta.get("aplica_em") or []
    if not isinstance(regras, list) or not regras:
        return None
    sub_imp = str(imp.meta.get("subcategoria") or "").upper()
    galho_imp = str(imp.meta.get("galho") or "")
    escopos = _escopo_efetivo(imp, etapa)
    for item in regras:
        s = str(item or "").strip()
        if not s:
            continue
        if s.lower().startswith("galho:"):
            if s.split(":", 1)[1].strip() == galho_imp and galho_imp:
                return f"aplica_em ({s})"
        elif _padrao_arquivo(s):
            if any(_escopo_toca(esc, s) for esc in escopos):
                return f"aplica_em ({s})"
        elif s.upper() == sub_imp and sub_imp:
            return f"aplica_em ({s.upper()})"
    return None


def regras_automaticas(imp, etapa, ids):
    """Retorna (invariantes, por_escopo) como listas de (id, motivo), ordenadas por importância e ID."""
    inv, esc = [], []
    ordem = lambda d: (d.meta.get("importancia") if isinstance(d.meta.get("importancia"), int) else 9, d.id)
    for c in sorted((x for x in ids.values() if x.tipo == "caracteristica" and x.meta.get("status") == "ativa"), key=ordem):
        mot = regra_aplica_em(c, imp, etapa)
        if not mot:
            continue
        if mot == "sempre":
            inv.append((c.id, mot))
        else:
            esc.append((c.id, mot))
    return inv, esc


def sugestoes_refs(imp, etapa, docs, reg, ja_incluidos, limite=5):
    """Sugere características ativas possivelmente esquecidas, por busca determinística (título + aceite + sinônimos)."""
    if imp.meta.get("descoberta"):
        return []
    partes = [str(imp.meta.get("titulo") or ""), str(imp.meta.get("subcategoria") or "")]
    if etapa:
        partes += [str(etapa.get("titulo") or ""), str(etapa.get("aceite") or "")]
    consulta = " ".join(p for p in partes if p).strip()
    if not consulta:
        return []
    achados = buscar(consulta, docs, reg, limite=15, tipo="caracteristica")
    out = []
    for nota, c in achados:
        if c.id in ja_incluidos or c.meta.get("status") != "ativa":
            continue
        if nota >= 3.5:
            out.append((c, nota))
        if len(out) >= limite:
            break
    return out


def refs_da_etapa(d, etapa):
    """refs que o pacote usa: as da etapa (ou da etapa-tópico, numa mini-etapa); sem elas, as da implantação."""
    if etapa:
        cand = etapa.get("refs")
        if not (isinstance(cand, list) and cand) and pai_etapa(etapa.get("id")):
            pe = next((x for x in d.etapas() if str(x.get("id")) == pai_etapa(etapa.get("id"))), None)
            cand = pe.get("refs") if pe else None
        if isinstance(cand, list) and cand:
            return [str(x) for x in cand], "da etapa"
    return [str(x) for x in (d.meta.get("refs") or [])], "da implantação"


def regras_por_caminho_fora_do_pacote(d, etapa, ids, arquivos, no_pacote=None):
    """Características com aplica_em por caminho que valem para arquivos alterados mas não estavam no pacote.

    O pacote injeta aplica_em pelo escopo declarado; isto confere, depois, os arquivos que a etapa tocou de fato.
    no_pacote: IDs que o ctx pacote gravou ao ativar a etapa; sem eles, o pacote é recalculado."""
    if d.meta.get("spike") is True or d.meta.get("descoberta") or not arquivos:
        return []
    if no_pacote is None:
        refs, _ = refs_da_etapa(d, etapa)
        inv, esc = regras_automaticas(d, etapa, ids)
        no_pacote = set(refs) | {x for x, _ in inv + esc} | {dl["alvo"] for dl in deltas(d)}
    no_pacote = set(no_pacote)
    out = []
    for c in sorted(ids.values(), key=lambda x: x.id):
        if c.tipo != "caracteristica" or c.meta.get("status") != "ativa" or c.id in no_pacote:
            continue
        padroes = [str(x) for x in (c.meta.get("aplica_em") or []) if _padrao_arquivo(x)]
        tocados = [f for f in arquivos if any(_casa_caminho(f, p) for p in padroes)]
        if tocados:
            out.append((c, tocados))
    return out


# ---------------------------------------------------------------- YAML mínimo (frontmatter)
# Suporta o subconjunto usado pelo método: chave: valor, listas inline [a, b]
# e listas de itens (escalares ou mapas simples), como em "etapas:".

RE_CHAVE = re.compile(r"^([A-Za-z_][\w-]*)\s*:(?:\s+(.*)|\s*)$")


def _strip_comentario(s):
    out, q, i = [], None, 0
    while i < len(s):
        ch = s[i]
        if q:
            out.append(ch)
            if q == '"' and ch == "\\" and i + 1 < len(s):
                out.append(s[i + 1])
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            out.append(ch)
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            break
        else:
            out.append(ch)
        i += 1
    return "".join(out).rstrip()


def _comentario(linha):
    limpa = _strip_comentario(linha)
    resto = linha.rstrip()[len(limpa):].strip()
    return resto if resto.startswith("#") else ""


def _dividir_itens(s):
    itens, buf, q, i = [], [], None, 0
    while i < len(s):
        ch = s[i]
        if q:
            buf.append(ch)
            if q == '"' and ch == "\\" and i + 1 < len(s):
                buf.append(s[i + 1])
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            buf.append(ch)
        elif ch == ",":
            itens.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    itens.append("".join(buf))
    return [x.strip() for x in itens if x.strip()]


def valor(s):
    s = s.strip()
    if s in ("", "~", "null", "Null", "NULL"):
        return None
    if s in ("true", "True"):
        return True
    if s in ("false", "False"):
        return False
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if s.startswith("[") and s.endswith("]"):
        return [valor(x) for x in _dividir_itens(s[1:-1])]
    if len(s) >= 2 and s[0] == s[-1] == '"':
        inner, res, i = s[1:-1], [], 0
        while i < len(inner):
            if inner[i] == "\\" and i + 1 < len(inner):
                nx = inner[i + 1]
                res.append({"n": "\n", "t": "\t"}.get(nx, nx))
                i += 2
            else:
                res.append(inner[i])
                i += 1
        return "".join(res)
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    return s


def parse_yaml(texto):
    linhas = texto.split("\n")
    dados, i = {}, 0
    while i < len(linhas):
        bruta = linhas[i]
        linha = _strip_comentario(bruta)
        if not linha.strip():
            i += 1
            continue
        if linha[0] in " \t":
            raise ValueError(f"frontmatter linha {i + 1}: indentação inesperada: {bruta.strip()}")
        m = RE_CHAVE.match(linha)
        if not m:
            raise ValueError(f"frontmatter linha {i + 1}: esperado 'chave: valor': {bruta.strip()}")
        chave, resto = m.group(1), (m.group(2) or "")
        i += 1
        if resto.strip():
            dados[chave] = valor(resto)
            continue
        itens, atual, ind_traco = [], None, None
        while i < len(linhas):
            l = _strip_comentario(linhas[i])
            if not l.strip():
                i += 1
                continue
            if l[0] not in " \t":
                break
            ind = len(l) - len(l.lstrip())
            conteudo = l.strip()
            if conteudo == "-" or conteudo.startswith("- "):
                ind_traco = ind
                item = conteudo[1:].strip()
                mm = RE_CHAVE.match(item)
                if mm and item[:1] not in "\"'":
                    atual = {mm.group(1): valor(mm.group(2) or "")}
                    itens.append(atual)
                else:
                    atual = None
                    itens.append(valor(item))
            else:
                mm = RE_CHAVE.match(conteudo)
                if not (mm and isinstance(atual, dict) and ind_traco is not None and ind > ind_traco):
                    raise ValueError(f"frontmatter linha {i + 1}: estrutura não suportada: {linhas[i].strip()}")
                atual[mm.group(1)] = valor(mm.group(2) or "")
            i += 1
        dados[chave] = itens if itens else None
    return dados


def fmt(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    if isinstance(v, dict):
        v = json.dumps(v, ensure_ascii=False)
    s = str(v)
    precisa = (
        s == ""
        or re.search(r"[:#\[\]{},\"'\n\\]", s)
        or s != s.strip()
        or s[:1] in "-?&*!|>%@`"
        or s.lower() in ("null", "true", "false", "~")
        or re.fullmatch(r"-?\d+", s)
    )
    if precisa:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    return s


def bloco_etapa(e, ind="  "):
    out = []
    for n, (k, v) in enumerate(e.items()):
        out.append((ind + "- " if n == 0 else ind + "  ") + f"{k}: {fmt(v)}")
    return out


def montar_fm(meta):
    linhas = []
    for k, v in meta.items():
        if k == "etapas":
            continue
        linhas.append(f"{k}: {fmt(v)}")
    if "etapas" in meta:
        etapas = meta["etapas"] or []
        linhas.append("etapas:" if etapas else "etapas: []")
        for e in etapas:
            linhas += bloco_etapa(e)
    return "\n".join(linhas)


def fm_set(fm, chave, v):
    """Troca (ou cria) uma chave de primeiro nível, preservando comentários."""
    linhas = fm.split("\n")
    nova = f"{chave}: {fmt(v)}"
    for i, l in enumerate(linhas):
        if re.match(rf"^{re.escape(chave)}\s*:", l):
            com = _comentario(l)
            j = i + 1
            if not _strip_comentario(l).split(":", 1)[1].strip():
                while j < len(linhas) and linhas[j][:1] in (" ", "\t"):
                    j += 1
            linhas[i:j] = [nova + (f"  {com}" if com else "")]
            return "\n".join(linhas)
    while linhas and not linhas[-1].strip():
        linhas.pop()
    return "\n".join(linhas + [nova])


def fm_set_etapa(fm, etapa_id, chave, v):
    linhas = fm.split("\n")
    ini = ind_traco = None
    for i, l in enumerate(linhas):
        m = re.match(r"^(\s*)-\s+id\s*:\s*(.+?)\s*$", _strip_comentario(l))
        if m and str(valor(m.group(2))) == etapa_id:
            ini, ind_traco = i, len(m.group(1))
            break
    if ini is None:
        raise KeyError(etapa_id)
    fim = ini + 1
    while fim < len(linhas) and linhas[fim].strip() and (len(linhas[fim]) - len(linhas[fim].lstrip())) > ind_traco:
        fim += 1
    ind_campo = ind_traco + 2
    for k in range(ini + 1, fim):
        ind_campo = len(linhas[k]) - len(linhas[k].lstrip())
        m = re.match(rf"^\s*{re.escape(chave)}\s*:", linhas[k])
        if m:
            com = _comentario(linhas[k])
            linhas[k] = " " * ind_campo + f"{chave}: {fmt(v)}" + (f"  {com}" if com else "")
            return "\n".join(linhas)
    linhas.insert(fim, " " * ind_campo + f"{chave}: {fmt(v)}")
    return "\n".join(linhas)


def fm_add_etapa(fm, e):
    linhas = fm.split("\n")
    for i, l in enumerate(linhas):
        if re.match(r"^etapas\s*:", l):
            if _strip_comentario(l).split(":", 1)[1].strip() == "":
                j = i + 1
                while j < len(linhas) and linhas[j][:1] in (" ", "\t"):
                    j += 1
                linhas[j:j] = bloco_etapa(e)
            else:
                linhas[i:i + 1] = ["etapas:"] + bloco_etapa(e)
            return "\n".join(linhas)
    while linhas and not linhas[-1].strip():
        linhas.pop()
    return "\n".join(linhas + ["etapas:"] + bloco_etapa(e))


def separar(texto):
    if texto.startswith("---\n"):
        fim = texto.find("\n---", 3)
        while fim != -1:
            depois = texto[fim + 4:fim + 5]
            if depois in ("", "\n"):
                return texto[4:fim] if fim >= 4 else "", texto[fim + 5:], True
            fim = texto.find("\n---", fim + 4)
    return "", texto, False


# ---------------------------------------------------------------- documentos

class Doc:
    def __init__(self, path):
        self.path = Path(path).resolve()
        bruto = self.path.read_bytes()
        self.hash = hashlib.sha256(bruto).hexdigest()
        self.crlf = b"\r\n" in bruto
        texto = bruto.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        self.fm, self.corpo, self.tem_fm = separar(texto)
        self.meta, self.erro = {}, None
        if self.tem_fm:
            try:
                self.meta = parse_yaml(self.fm)
            except ValueError as e:
                self.erro = str(e)
        else:
            self.erro = "sem frontmatter (bloco --- no início do arquivo)"

    @property
    def id(self):
        v = self.meta.get("id")
        return str(v) if v is not None else None

    @property
    def tipo(self):
        return self.meta.get("tipo")

    def etapas(self):
        e = self.meta.get("etapas") or []
        return sorted([x for x in e if isinstance(x, dict)], key=lambda x: chave_etapa(x.get("id")))

    def recarregar_meta(self):
        self.meta = parse_yaml(self.fm)

    def intacto(self):
        """Pré-condição de escrita: o arquivo ainda é o que o ctx leu (mesmo hash)."""
        try:
            return hashlib.sha256(self.path.read_bytes()).hexdigest() == self.hash
        except FileNotFoundError:
            return False

    def salvar(self):
        if not self.intacto():
            falhar(f"{rel(self.path)} mudou desde que o ctx o leu (outra sessão, agente ou pessoa gravou nele). "
                   "Nada foi gravado neste arquivo. Rode o comando de novo para trabalhar sobre a versão atual.")
        escrever(self.path, "---\n" + self.fm.strip("\n") + "\n---\n" + self.corpo, crlf=self.crlf)
        self.hash = hashlib.sha256(self.path.read_bytes()).hexdigest()


def conferir_intactos(docs):
    """Confere todos os arquivos antes de gravar o primeiro, para nunca gravar pela metade."""
    mudados = sorted({rel(d.path) for d in docs if not d.intacto()})
    if mudados:
        falhar("estes arquivos mudaram desde que o ctx os leu (outra sessão, agente ou pessoa gravou neles): "
               + ", ".join(mudados) + ". Nada foi gravado. Rode o comando de novo.")


def carregar_docs():
    docs = []
    for pasta in (CAR, IMP, DEC, APR):
        if pasta.exists():
            for p in sorted(pasta.rglob("*.md")):
                docs.append(Doc(p))
    return docs


def mapa_ids(docs):
    ids = {}
    for d in docs:
        if not d.erro and d.id and d.id not in ids:
            ids[d.id] = d
    return ids


def proximo_id(prefixo, docs, reservados=()):
    n = 0
    pat = re.compile(rf"^{re.escape(prefixo)}(\d{{4}})")
    for d in docs:
        m = pat.match(d.id or "")
        if m:
            n = max(n, int(m.group(1)))
        m = pat.match(d.path.name)
        if m:
            n = max(n, int(m.group(1)))
    for r in reservados:
        m = pat.match(r)
        if m:
            n = max(n, int(m.group(1)))
    return f"{prefixo}{n + 1:04d}"


def carregar_registro():
    if not REGISTRO.exists():
        return {"categorias": {}, "subcategorias": {}, "contratos": []}
    reg = json.loads(REGISTRO.read_text(encoding="utf-8"))
    reg.setdefault("categorias", {})
    reg.setdefault("subcategorias", {})
    reg.setdefault("contratos", [])
    return reg


def salvar_registro(reg):
    escrever(REGISTRO, json.dumps(reg, ensure_ascii=False, indent=2) + "\n")


def nome_cod(reg, secao, cod):
    return (reg.get(secao, {}).get(cod) or {}).get("nome", cod)


def modelo(tipo, titulo):
    p = MOD / f"{tipo}.md"
    if p.exists():
        return ler(p).replace("{titulo}", titulo)
    return f"# {titulo}\n"


def secao(corpo, nome):
    """Retorna (ini, fim) das linhas da seção '## nome' (fim exclusivo) ou None."""
    linhas = corpo.split("\n")
    alvo = norm(nome)
    ini = None
    for i, l in enumerate(linhas):
        if re.match(r"^##\s+", l):
            if ini is not None:
                return ini, i
            if norm(l[2:]) == alvo:
                ini = i
    return (ini, len(linhas)) if ini is not None else None


def adicionar_na_secao(corpo, nome, linha_nova):
    linhas = corpo.split("\n")
    s = secao(corpo, nome)
    if s is None:
        while linhas and not linhas[-1].strip():
            linhas.pop()
        linhas += ["", f"## {nome}", "", linha_nova, ""]
        return "\n".join(linhas)
    ini, fim = s
    # remove marcador vazio "- " deixado pelo modelo
    for k in range(ini + 1, fim):
        if linhas[k].strip() in ("-", "*"):
            del linhas[k]
            fim -= 1
            break
    ultimo = ini
    em_coment = False
    for k in range(ini + 1, fim):
        t = linhas[k].strip()
        if "<!--" in t and "-->" not in t:
            em_coment = True
        if t:
            ultimo = k
        if em_coment and "-->" in t:
            em_coment = False
    linhas.insert(ultimo + 1, linha_nova)
    return "\n".join(linhas)


def remover_da_secao(corpo, nome, texto):
    linhas = corpo.split("\n")
    s = secao(corpo, nome)
    if s is None:
        return None
    ini, fim = s
    alvo = " ".join(texto.split())
    for k in range(ini + 1, fim):
        m = re.match(r"^\s*[-*]\s+(.*)$", linhas[k])
        if m and " ".join(m.group(1).split()) == alvo:
            del linhas[k]
            return "\n".join(linhas)
    return None


def linhas_secao(corpo, nome):
    s = secao(corpo, nome)
    if s is None:
        return []
    return [l for l in corpo.split("\n")[s[0] + 1:s[1]] if l.strip()]


def texto_secao(corpo, nome):
    """Texto de uma seção, sem comentários de instrução e sem marcadores vazios."""
    s = secao(corpo, nome)
    if s is None:
        return ""
    t = re.sub(r"<!--.*?-->", "", "\n".join(corpo.split("\n")[s[0] + 1:s[1]]), flags=re.S)
    return "\n".join(l for l in t.split("\n") if l.strip() and l.strip() not in ("-", "*")).strip()


def sem_historico(texto):
    """Frontmatter e corpo sem a seção Histórico: o que muda de fato numa regra."""
    fm, corpo, _ = separar(texto)
    s = secao(corpo, "Histórico")
    if s is not None:
        ls = corpo.split("\n")
        corpo = "\n".join(ls[:s[0]] + ls[s[1]:])
    return fm.strip() + "\n" + corpo.strip()


def linhas_fora_de_comentario(corpo):
    em = False
    for i, l in enumerate(corpo.split("\n")):
        if em:
            if "-->" in l:
                em = False
            continue
        if "<!--" in l:
            if "-->" not in l.split("<!--", 1)[1]:
                em = True
            continue
        yield i, l


def deltas(doc):
    out = []
    for i, l in linhas_fora_de_comentario(doc.corpo):
        m = RE_DELTA.match(l)
        if m:
            out.append({"linha": i, "aplicada": bool(m.group(1)), "alvo": m.group(2), "op": m.group(3), "texto": m.group(4)})
    return out


# ---------------------------------------------------------------- git

def git(*args):
    try:
        r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return 127, "git não encontrado"
    return r.returncode, (r.stdout or "") if r.returncode == 0 else (r.stdout or "") + (r.stderr or "")


def em_git():
    return git("rev-parse", "--is-inside-work-tree")[0] == 0


def arquivos_sujos():
    code, out = git("status", "--porcelain", "-z", "--untracked-files=all")
    if code != 0:
        return []
    res, partes, i = [], out.split("\0"), 0
    while i < len(partes):
        e = partes[i]
        if len(e) > 3:
            res.append(e[3:])
            if e[0] in "RC":
                i += 1
        i += 1
    return res


def commits_por_etapa():
    if not em_git():
        return {}
    code, out = git("log", "--no-merges", "--format=%H%x1f%s%x1f%b%x1e")
    if code != 0:
        return {}
    mapa = {}
    for reg in out.split("\x1e"):
        partes = reg.strip("\n").split("\x1f")
        if len(partes) < 3:
            continue
        h, assunto, corpo = partes[0].strip(), partes[1], partes[2]
        for m in re.finditer(r"^Etapa:\s*(\S+)\s*$", corpo, re.M):
            mapa.setdefault(m.group(1), []).append((h[:10], assunto))
    return mapa


# ---------------------------------------------------------------- índices

CAB = "<!-- Gerado por `python contexto/ctx.py indexar`. Não edite: mudanças manuais são sobrescritas. -->\n\n"


def _link(de_rel, doc):
    origem = (IDX / de_rel).parent
    return os.path.relpath(doc.path, origem).replace("\\", "/")


def _galho_arquivo(g):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(g)).strip("-") or "sem-galho"


def _progresso(d):
    et = d.etapas()
    return sum(1 for e in et if e.get("status") == "concluida"), len(et)


def _proxima_etapa(d):
    """Primeira etapa aberta cujas mini-etapas já terminaram (a etapa-tópico fecha depois das mini-etapas)."""
    et = d.etapas()
    abertas = []
    for e in et:
        if e.get("status") not in ("em_andamento", "pendente"):
            continue
        filhas = [x for x in et if pai_etapa(x.get("id")) == str(e.get("id"))]
        if any(x.get("status") != "concluida" for x in filhas):
            continue
        abertas.append(e)
    abertas.sort(key=lambda e: (0 if e.get("status") == "em_andamento" else 1, chave_etapa(e.get("id"))))
    return abertas[0] if abertas else None


def galhos(imps):
    grupos = {}
    for d in imps:
        grupos.setdefault(str(d.meta.get("galho") or "sem-galho"), []).append(d)
    def chave(item):
        g, ds = item
        imp = min((d.meta.get("importancia") or 9) if isinstance(d.meta.get("importancia"), int) else 9 for d in ds)
        prazo = min(str(d.meta.get("prazo") or "9999-99-99") for d in ds)
        return (imp, prazo, g)
    ordenados = sorted(grupos.items(), key=chave)
    for _, ds in ordenados:
        ds.sort(key=lambda d: (d.meta.get("importancia") if isinstance(d.meta.get("importancia"), int) else 9, str(d.meta.get("prazo") or "9999"), d.id))
    return ordenados


def gerar_indices(docs, reg):
    arqs = {}
    ok = [d for d in docs if not d.erro and d.id]
    cars = [d for d in ok if d.tipo == "caracteristica"]
    imps = [d for d in ok if d.tipo == "implantacao"]
    decs = [d for d in ok if d.tipo == "decisao"]
    aprs = [d for d in ok if d.tipo == "aprendizado"]
    ordem_car = lambda d: (d.meta.get("importancia") if isinstance(d.meta.get("importancia"), int) else 9, d.id)

    # características por subcategoria
    subs_car = sorted({str(d.meta.get("subcategoria")) for d in cars})
    for sub in subs_car:
        nome = f"caracteristicas/{sub}.md"
        linhas = [f"# Características · {sub} · {nome_cod(reg, 'subcategorias', sub)}", ""]
        porcat = {}
        for d in cars:
            if str(d.meta.get("subcategoria")) == sub:
                porcat.setdefault(str(d.meta.get("categoria")), []).append(d)
        for cat in sorted(porcat):
            linhas += [f"## {cat} · {nome_cod(reg, 'categorias', cat)}", ""]
            portema = {}
            for d in porcat[cat]:
                portema.setdefault(str(d.meta.get("tema") or ""), []).append(d)
            for tema in sorted(portema, key=lambda x: (x != "", x)):
                if tema:
                    linhas += [f"### {tema}", ""]
                for d in sorted(portema[tema], key=ordem_car):
                    item = f"[{d.id}]({_link(nome, d)}) {d.meta.get('titulo')} · importância {d.meta.get('importancia')}"
                    if d.meta.get("protegida") is True:
                        item += " · protegida"
                    if d.meta.get("sempre") is True:
                        item += " · sempre"
                    elif d.meta.get("aplica_em"):
                        ap = ", ".join(str(x) for x in d.meta.get("aplica_em"))
                        item += f" · aplica_em: {ap}"
                    if d.meta.get("status") == "obsoleta":
                        item = f"~~{item}~~ · obsoleta, substituída por {d.meta.get('substituida_por')}"
                    linhas.append(f"- {item}")
                linhas.append("")
        arqs[nome] = CAB + "\n".join(linhas).rstrip() + "\n"

    # implantações por subcategoria
    subs_imp = sorted({str(d.meta.get("subcategoria")) for d in imps})
    for sub in subs_imp:
        nome = f"implantacoes/{sub}.md"
        linhas = [f"# Implantações · {sub} · {nome_cod(reg, 'subcategorias', sub)}", ""]
        for d in sorted([d for d in imps if str(d.meta.get("subcategoria")) == sub], key=lambda d: d.id):
            c, t = _progresso(d)
            tag_spike = " · spike" if d.meta.get("spike") is True else ""
            linhas.append(f"- [{d.id}]({_link(nome, d)}) {d.meta.get('titulo')} · galho {d.meta.get('galho')}{tag_spike} · {d.meta.get('status')} · {c}/{t} etapas")
        arqs[nome] = CAB + "\n".join(linhas).rstrip() + "\n"

    # árvore
    gs = galhos(imps)
    linhas = ["# Árvore", "", "Galhos ordenados por importância e prazo. Cada galho é um braço do projeto.", ""]
    if gs:
        linhas += ["| Galho | Implantações | Etapas concluídas | Próxima etapa |", "|---|---|---|---|"]
    for g, ds in gs:
        c = sum(_progresso(d)[0] for d in ds)
        t = sum(_progresso(d)[1] for d in ds)
        concl = sum(1 for d in ds if d.meta.get("status") == "concluida")
        prox = next((f"{e.get('id')} {e.get('titulo')}" for d in ds if d.meta.get("status") not in ("concluida", "bloqueada") for e in [_proxima_etapa(d)] if e), "nenhuma")
        linhas.append(f"| [{g}]({_galho_arquivo(g)}.md) | {len(ds)} ({concl} concluídas) | {c}/{t} | {prox} |")
        gl = [f"# Galho {g}", ""]
        for d in ds:
            extra = f", prazo {d.meta.get('prazo')}" if d.meta.get("prazo") else ""
            if d.meta.get("spike") is True:
                extra += " · spike"
            if d.meta.get("escopo"):
                extra += f" · escopo: {', '.join(str(x) for x in d.meta.get('escopo'))}"
            gl += [f"## [{d.id}]({_link('arvore/' + _galho_arquivo(g) + '.md', d)}) · {d.meta.get('titulo')}",
                   "", f"Status: {d.meta.get('status')} · importância {d.meta.get('importancia')}{extra}", ""]
            for e in d.etapas():
                marca = "x" if e.get("status") == "concluida" else " "
                info = e.get("status")
                if e.get("concluida_em"):
                    info += f" em {e.get('concluida_em')}"
                recuo = "  " if pai_etapa(e.get("id")) else ""
                gl.append(f"{recuo}- [{marca}] {e.get('id')} {e.get('titulo')} · {info}")
            gl.append("")
        arqs[f"arvore/{_galho_arquivo(g)}.md"] = CAB + "\n".join(gl).rstrip() + "\n"
    arqs["arvore/README.md"] = CAB + "\n".join(linhas).rstrip() + "\n"

    # decisões e aprendizados
    linhas = ["# Decisões (ADRs)", ""]
    for d in sorted(decs, key=lambda d: d.id):
        linhas.append(f"- [{d.id}]({_link('decisoes.md', d)}) {d.meta.get('titulo')} · {d.meta.get('status')} · {d.meta.get('criado') or ''}".rstrip(" ·"))
    arqs["decisoes.md"] = CAB + "\n".join(linhas).rstrip() + "\n"
    linhas = ["# Aprendizados", ""]
    for d in sorted(aprs, key=lambda d: d.id):
        linhas.append(f"- [{d.id}]({_link('aprendizados.md', d)}) {d.meta.get('titulo')} · {d.meta.get('implantacao')} · {d.meta.get('status')}")
    arqs["aprendizados.md"] = CAB + "\n".join(linhas).rstrip() + "\n"

    # histórico (geral e por subcategoria)
    sub_imp = {d.id: str(d.meta.get("subcategoria") or "GERAL") for d in imps}
    def sub_de(d):
        if d.tipo == "aprendizado":
            return sub_imp.get(str(d.meta.get("implantacao")), "GERAL")
        return str(d.meta.get("subcategoria") or "GERAL")
    eventos = []
    for d in cars + imps + decs:
        s = secao(d.corpo, "Histórico")
        if s:
            for l in d.corpo.split("\n")[s[0] + 1:s[1]]:
                m = re.match(r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2})\s*·\s*(.+)$", l)
                if m:
                    eventos.append((m.group(1), f"{d.id} · {m.group(2)}", sub_de(d)))
    for d in imps:
        for e in d.etapas():
            if e.get("concluida_em"):
                eventos.append((str(e["concluida_em"]), f"{e.get('id')} concluída: {e.get('titulo')}", sub_de(d)))
        if d.meta.get("concluida_em"):
            eventos.append((str(d.meta["concluida_em"]), f"{d.id} concluída: {d.meta.get('titulo')}", sub_de(d)))
    for d in decs + aprs:
        if d.meta.get("criado"):
            eventos.append((str(d.meta["criado"]), f"{d.id} registrado: {d.meta.get('titulo')}", sub_de(d)))

    def montar_hist(evs, titulo, com_sub):
        ls = [titulo, "", "Mudanças em características e implantações, etapas concluídas, decisões e aprendizados, do mais recente ao mais antigo.", ""]
        data_atual = None
        for data, txt, sub in sorted(evs, key=lambda x: (x[0], x[1]), reverse=True):
            if data != data_atual:
                ls += ["", f"## {data}", ""]
                data_atual = data
            ls.append(f"- [{sub}] {txt}" if com_sub else f"- {txt}")
        return CAB + "\n".join(ls).rstrip() + "\n"
    arqs["historico.md"] = montar_hist(eventos, "# Histórico", True)
    for sub in sorted({e[2] for e in eventos}):
        arqs[f"historico/{sub}.md"] = montar_hist([e for e in eventos if e[2] == sub],
                                                  f"# Histórico · {sub} · {nome_cod(reg, 'subcategorias', sub)}", False)

    # cronograma (sem datas relativas a hoje, para o índice não mudar sozinho)
    marcos = {}
    for d in imps:
        marcos.setdefault(str(d.meta.get("marco") or ""), []).append(d)
    def ordem_marco(item):
        nome, ds = item
        return (nome == "", min(str(d.meta.get("prazo") or "9999-99-99") for d in ds), nome)
    linhas = ["# Cronograma", "", "Implantações por marco, em ordem de prazo. Alertas de atraso: `python contexto/ctx.py cronograma`.", ""]
    for nome, ds in sorted(marcos.items(), key=ordem_marco):
        linhas += [f"## {nome or 'Sem marco'}", "", "| Implantação | Galho | Prazo | Status | Etapas | Depende de |", "|---|---|---|---|---|---|"]
        for d in sorted(ds, key=lambda d: (str(d.meta.get("prazo") or "9999"), d.id)):
            c, t = _progresso(d)
            deps = ", ".join(str(x) for x in (d.meta.get("depende_de") or [])) or "-"
            linhas.append(f"| [{d.id}]({_link('cronograma.md', d)}) {d.meta.get('titulo')} | {d.meta.get('galho')} | "
                          f"{d.meta.get('prazo') or '-'} | {d.meta.get('status')} | {c}/{t} | {deps} |")
        linhas.append("")
    arqs["cronograma.md"] = CAB + "\n".join(linhas).rstrip() + "\n"

    # visão de arquitetura (inspirada no arc42), montada a partir dos MDs
    linhas = ["# Visão de arquitetura", "",
              "Montada a partir das características e decisões ativas (estrutura inspirada no arc42). "
              "Cada item aponta para o MD de origem.", ""]
    ativos = sorted([d for d in cars if d.meta.get("status") == "ativa"], key=ordem_car)
    usados = set()
    regras_arq = dict(SECOES_ARQUITETURA)
    por_categoria = [tt for tt, _ in SECOES_ARQUITETURA if tt.split(".")[0] in ("1", "11", "12")]
    ordem_atrib = por_categoria + [tt for tt, _ in SECOES_ARQUITETURA if tt not in por_categoria]
    atribuicao = {}
    for titulo in ordem_atrib:
        for d in ativos:
            if d.id not in usados and regras_arq[titulo](str(d.meta.get("categoria")), str(d.meta.get("subcategoria"))):
                atribuicao.setdefault(titulo, []).append(d)
                usados.add(d.id)
    secoes_arq = [(tt, atribuicao.get(tt, [])) for tt, _ in SECOES_ARQUITETURA]
    secoes_arq.insert(3, ("4. Estratégia e decisões", [d for d in sorted(decs, key=lambda d: d.id) if d.meta.get("status") == "aceita"]))
    outros = [d for d in ativos if d.id not in usados]
    if outros:
        secoes_arq.append(("13. Outras características", outros))
    for titulo, itens in secoes_arq:
        linhas += [f"## {titulo}", ""]
        if not itens:
            linhas += ["_Ainda não definido._", ""]
            continue
        for d in itens:
            linhas.append(f"- [{d.id}]({_link('arquitetura.md', d)}) {d.meta.get('titulo')}")
        linhas.append("")
    arqs["arquitetura.md"] = CAB + "\n".join(linhas).rstrip() + "\n"

    # índice geral
    linhas = ["# Índice geral do contexto", "",
              f"{len(cars)} características ({sum(1 for d in cars if d.meta.get('status') == 'ativa')} ativas), "
              f"{len(imps)} implantações ({sum(1 for d in imps if d.meta.get('status') == 'concluida')} concluídas), "
              f"{len(decs)} decisões, {len(aprs)} aprendizados.", "",
              "Comece pela busca (`python contexto/ctx.py buscar \"assunto\"`) ou desça pelo índice da subcategoria.", "",
              "## Características por subcategoria", ""]
    for sub in subs_car:
        ds = [d for d in cars if str(d.meta.get("subcategoria")) == sub]
        cats = ", ".join(f"{c} {n}" for c, n in sorted({(str(d.meta.get('categoria')), sum(1 for x in ds if x.meta.get('categoria') == d.meta.get('categoria'))) for d in ds}))
        linhas.append(f"- [{sub} · {nome_cod(reg, 'subcategorias', sub)}](caracteristicas/{sub}.md): {len(ds)} ({cats})")
    linhas += ["", "## Implantações por subcategoria", ""]
    for sub in subs_imp:
        ds = [d for d in imps if str(d.meta.get("subcategoria")) == sub]
        linhas.append(f"- [{sub} · {nome_cod(reg, 'subcategorias', sub)}](implantacoes/{sub}.md): {len(ds)} ({sum(1 for d in ds if d.meta.get('status') == 'concluida')} concluídas)")
    linhas += ["", "## Outros índices", "",
               "- [Visão de arquitetura](arquitetura.md)",
               "- [Árvore: status por galho](arvore/README.md)",
               "- [Cronograma](cronograma.md)",
               "- [Decisões (ADRs)](decisoes.md)",
               "- [Aprendizados](aprendizados.md)",
               "- [Histórico](historico.md) (por subcategoria em `historico/`)",
               "- Commits de cada etapa: `python contexto/ctx.py rastrear <ETAPA ou arquivo>`"]
    linhas += ["", "## Códigos", "", "| Código | Nome | Tipo | Sinônimos |", "|---|---|---|---|"]
    for secao_reg, rotulo in (("categorias", "categoria"), ("subcategorias", "subcategoria")):
        for cod in sorted(reg.get(secao_reg, {})):
            info = reg[secao_reg][cod]
            linhas.append(f"| {cod} | {info.get('nome', '')} | {rotulo} | {', '.join(info.get('sinonimos', []))} |")
    arqs["README.md"] = CAB + "\n".join(linhas).rstrip() + "\n"
    return arqs


def escrever_indices(docs, reg):
    arqs = gerar_indices(docs, reg)
    mudou = 0
    for nome, conteudo in arqs.items():
        if escrever_se_mudou(IDX / nome, conteudo):
            mudou += 1
    if IDX.exists():
        for p in IDX.rglob("*.md"):
            if p.relative_to(IDX).as_posix() not in arqs:
                p.unlink()
                mudou += 1
    return len(arqs), mudou


def indices_desatualizados(docs, reg):
    arqs = gerar_indices(docs, reg)
    for nome, conteudo in arqs.items():
        p = IDX / nome
        if not p.exists() or ler(p) != conteudo:
            return True
    if IDX.exists():
        for p in IDX.rglob("*.md"):
            if p.relative_to(IDX).as_posix() not in arqs:
                return True
    return False


# ---------------------------------------------------------------- validação

def validar(docs=None, reg=None, verificar_indices=True):
    docs = carregar_docs() if docs is None else docs
    reg = carregar_registro() if reg is None else reg
    erros, avisos = [], []
    ids = {}
    for d in docs:
        r = rel(d.path)
        if d.erro:
            erros.append(f"{r}: {d.erro}")
            continue
        tipo = d.tipo
        if tipo not in PASTA_DO_TIPO:
            erros.append(f"{r}: tipo '{tipo}' inválido; use caracteristica, implantacao, decisao ou aprendizado")
            continue
        if PASTA_DO_TIPO[tipo] not in d.path.parents:
            erros.append(f"{r}: tipo '{tipo}' deveria estar em {rel(PASTA_DO_TIPO[tipo])}/")
        for c in OBRIGATORIOS[tipo]:
            if d.meta.get(c) in (None, ""):
                erros.append(f"{r}: campo obrigatório '{c}' ausente")
        did = d.id
        if not did or not RE_ID[tipo].match(did):
            erros.append(f"{r}: id '{did}' fora do padrão de {tipo}")
            continue
        if not d.path.name.startswith(did):
            erros.append(f"{r}: o nome do arquivo deve começar com o id {did}")
        if did in ids:
            erros.append(f"{r}: id {did} duplicado (também em {rel(ids[did].path)})")
            continue
        ids[did] = d
        st = d.meta.get("status")
        if st not in STATUS[tipo]:
            erros.append(f"{r}: status '{st}' inválido; use {', '.join(sorted(STATUS[tipo]))}")
        if tipo in ("caracteristica", "implantacao"):
            imp = d.meta.get("importancia")
            if not (isinstance(imp, int) and not isinstance(imp, bool) and 1 <= imp <= 5):
                erros.append(f"{r}: importancia deve ser um número de 1 (mais alta) a 5")
        if tipo == "caracteristica":
            m = RE_ID[tipo].match(did)
            cat, sub = m.group(1), m.group(2)
            if d.meta.get("categoria") != cat or d.meta.get("subcategoria") != sub:
                erros.append(f"{r}: categoria/subcategoria não batem com o id {did}")
            if cat not in reg["categorias"]:
                erros.append(f"{r}: categoria {cat} não cadastrada (ctx categoria add {cat} \"Nome\")")
            if sub not in reg["subcategorias"]:
                erros.append(f"{r}: subcategoria {sub} não cadastrada (ctx subcategoria add {sub} \"Nome\")")
            if d.path.parent != (CAR / cat / sub).resolve():
                erros.append(f"{r}: deveria estar em {rel(CAR / cat / sub)}/")
            if d.meta.get("protegida") not in (None, True, False):
                erros.append(f"{r}: protegida deve ser true ou false")
            if d.meta.get("sempre") not in (None, True, False):
                erros.append(f"{r}: sempre deve ser true ou false")
            ap = d.meta.get("aplica_em")
            if ap is not None:
                if not isinstance(ap, list):
                    erros.append(f"{r}: aplica_em deve ser uma lista, ex.: [ARQ, \"src/api/**\"]")
                else:
                    for item in ap:
                        s = str(item or "").strip()
                        if not s or _padrao_arquivo(s) or s.lower().startswith("galho:"):
                            continue
                        if s.upper() not in reg["subcategorias"]:
                            avisos.append(f"{r}: aplica_em tem '{s}', que não é subcategoria cadastrada nem padrão de caminho")
        if tipo == "implantacao":
            sub = RE_ID[tipo].match(did).group(1)
            if d.meta.get("subcategoria") != sub:
                erros.append(f"{r}: subcategoria não bate com o id {did}")
            if sub not in reg["subcategorias"]:
                erros.append(f"{r}: subcategoria {sub} não cadastrada (ctx subcategoria add {sub} \"Nome\")")
            if d.path.parent != (IMP / sub).resolve():
                erros.append(f"{r}: deveria estar em {rel(IMP / sub)}/")
            if d.meta.get("spike") not in (None, True, False):
                erros.append(f"{r}: spike deve ser true ou false")
            if d.meta.get("escopo") is not None and not isinstance(d.meta.get("escopo"), list):
                erros.append(f"{r}: escopo deve ser uma lista de caminhos/globs, ex.: [\"src/api/**\"]")

    cpe = commits_por_etapa()
    git_ok = em_git()
    referenciados = set()
    skills_faltando = {}
    for d in ids.values():
        r, tipo = rel(d.path), d.tipo
        refs = d.meta.get("refs") or []
        if not isinstance(refs, list):
            erros.append(f"{r}: refs deve ser uma lista, ex.: [RG-SEG-0001, ADR-0002]")
            refs = []
        for x in refs:
            referenciados.add(str(x))
            if str(x) not in ids:
                erros.append(f"{r}: refs aponta para {x}, que não existe")
        sks = d.meta.get("skills") or []
        if isinstance(sks, list):
            for sk in sks:
                if not skill_existe(str(sk)):
                    skills_faltando.setdefault(str(sk), []).append(d.id)
        if tipo == "caracteristica" and d.meta.get("status") == "obsoleta":
            s = d.meta.get("substituida_por")
            if not s or str(s) not in ids:
                erros.append(f"{r}: característica obsoleta precisa de substituida_por com um id existente")
            else:
                referenciados.add(d.id)
                referenciados.add(str(s))
        if tipo == "implantacao":
            deps = d.meta.get("depende_de") or []
            if not isinstance(deps, list):
                erros.append(f"{r}: depende_de deve ser uma lista de IDs de implantações")
                deps = []
            prazo = d.meta.get("prazo")
            if prazo and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(prazo)):
                erros.append(f"{r}: prazo deve estar no formato AAAA-MM-DD")
                prazo = None
            for x in deps:
                alvo = ids.get(str(x))
                if alvo is None or alvo.tipo != "implantacao":
                    erros.append(f"{r}: depende_de aponta para {x}, que não é uma implantação existente")
                elif prazo and alvo.meta.get("prazo") and str(alvo.meta.get("prazo")) > str(prazo):
                    avisos.append(f"{r}: depende de {x}, que tem prazo depois ({alvo.meta.get('prazo')} > {prazo})")
            if prazo and str(prazo) < HOJE and d.meta.get("status") != "concluida":
                avisos.append(f"{r}: atrasada (prazo {prazo})")
            etapas = d.meta.get("etapas")
            if etapas is not None and not isinstance(etapas, list):
                erros.append(f"{r}: etapas deve ser uma lista")
                etapas = []
            etapas = d.etapas()
            if not etapas:
                avisos.append(f"{r}: implantação sem etapas")
            vistos, todas = set(), bool(etapas)
            ids_etapas = {str(x.get("id")) for x in etapas}
            sem_aceite = []
            for e in etapas:
                eid = str(e.get("id") or "")
                if not re.fullmatch(re.escape(d.id) + r"\.\d+(\.\d+)?", eid):
                    erros.append(f"{r}: etapa '{eid}' deve ter o formato {d.id}.N (mini-etapa: {d.id}.N.M)")
                pai = pai_etapa(eid)
                if pai and pai not in ids_etapas:
                    erros.append(f"{r}: mini-etapa {eid} sem a etapa {pai}")
                if eid in vistos:
                    erros.append(f"{r}: etapa {eid} duplicada")
                vistos.add(eid)
                if not e.get("titulo"):
                    erros.append(f"{r}: etapa {eid} sem titulo")
                erefs = e.get("refs") or []
                if not isinstance(erefs, list):
                    erros.append(f"{r}: refs da etapa {eid} deve ser uma lista")
                    erefs = []
                for x in erefs:
                    referenciados.add(str(x))
                    if str(x) not in ids:
                        erros.append(f"{r}: etapa {eid} tem refs para {x}, que não existe")
                if e.get("escopo") is not None and not isinstance(e.get("escopo"), list):
                    erros.append(f"{r}: escopo da etapa {eid} deve ser uma lista")
                est = e.get("status")
                if est not in STATUS_ETAPA:
                    erros.append(f"{r}: etapa {eid} com status '{est}' inválido")
                if est != "concluida":
                    todas = False
                    if not e.get("aceite") and not d.meta.get("descoberta") and not d.meta.get("spike"):
                        sem_aceite.append(eid)
                else:
                    if any(pai_etapa(x.get("id")) == eid and x.get("status") != "concluida" for x in etapas):
                        erros.append(f"{r}: etapa {eid} concluída com mini-etapas abertas")
                    if not e.get("migrada") and not d.meta.get("spike"):
                        if not (e.get("teste") or e.get("verificacao")):
                            avisos.append(f"{r}: etapa {eid} concluída sem teste nem verificação")
                        if git_ok and eid not in cpe:
                            avisos.append(f"{r}: etapa {eid} concluída sem commit com 'Etapa: {eid}'")
            if sem_aceite:
                avisos.append(f"{r}: {len(sem_aceite)} etapa(s) aberta(s) sem critério de aceite ({', '.join(sem_aceite[:6])})")
            st = d.meta.get("status")
            if st == "concluida" and not todas:
                erros.append(f"{r}: implantação marcada como concluída, mas tem etapas abertas")
            if todas and st != "concluida":
                avisos.append(f"{r}: todas as etapas estão concluídas; conclua a implantação com ctx concluir")
            if st != "concluida":
                for x in refs:
                    alvo = ids.get(str(x))
                    if alvo is not None and alvo.meta.get("status") == "obsoleta":
                        avisos.append(f"{r}: usa {x}, que está obsoleta; troque por {alvo.meta.get('substituida_por')}")
            for dl in deltas(d):
                referenciados.add(dl["alvo"])
                alvo = ids.get(dl["alvo"])
                if alvo is None or alvo.tipo != "caracteristica":
                    erros.append(f"{r}: mudança aponta para {dl['alvo']}, que não é uma característica existente")
        if tipo == "aprendizado":
            imp = str(d.meta.get("implantacao") or "")
            referenciados.add(imp)
            if imp not in ids or ids[imp].tipo != "implantacao":
                erros.append(f"{r}: implantacao '{imp}' não existe")
            for x in d.meta.get("vira_regra") or []:
                referenciados.add(str(x))
                if str(x) not in ids:
                    erros.append(f"{r}: vira_regra aponta para {x}, que não existe")

    grafo = {d.id: [str(x) for x in (d.meta.get("depende_de") or [])] for d in ids.values()
             if d.tipo == "implantacao" and isinstance(d.meta.get("depende_de") or [], list)}
    ciclo = achar_ciclo(grafo)
    if ciclo:
        erros.append("dependências em ciclo: " + " -> ".join(ciclo))
    for sk, quem in sorted(skills_faltando.items()):
        avisos.append(f"skill '{sk}' citada em {', '.join(quem[:6])} não foi encontrada (.agents/skills/{sk}/SKILL.md ou .claude/skills/{sk}/SKILL.md)")
    sempre_ativas = [d.id for d in ids.values() if d.tipo == "caracteristica" and d.meta.get("status") == "ativa" and d.meta.get("sempre") is True]
    if len(sempre_ativas) > MAX_SEMPRE:
        avisos.append(f"{len(sempre_ativas)} características ativas com sempre=true (recomendado até {MAX_SEMPRE}): "
                      f"{', '.join(sorted(sempre_ativas)[:8])}. Prefira aplica_em ou refs para manter o pacote enxuto.")
    imps_reais = [d for d in ids.values() if d.tipo == "implantacao" and not d.meta.get("descoberta")]
    for c in ids.values():
        if c.tipo == "caracteristica" and c.meta.get("status") == "ativa":
            if c.meta.get("sempre") is True:
                referenciados.add(c.id)
            elif c.meta.get("aplica_em"):
                if any(regra_aplica_em(c, imp) for imp in imps_reais):
                    referenciados.add(c.id)
    if any(d.tipo == "implantacao" for d in ids.values()):
        orfas = [d.id for d in ids.values() if d.tipo == "caracteristica" and d.meta.get("status") == "ativa"
                 and d.id not in referenciados and not (d.meta.get("refs") or [])]
        if orfas:
            amostra = ", ".join(sorted(orfas)[:12]) + (" ..." if len(orfas) > 12 else "")
            avisos.append(f"{len(orfas)} característica(s) órfã(s), sem nenhuma relação: {amostra}")
    if verificar_indices and indices_desatualizados(docs, reg):
        avisos.append("índices desatualizados: rode python contexto/ctx.py indexar")
    return erros, avisos


# ---------------------------------------------------------------- busca

STOP = set("""a o as os um uma uns umas de da do das dos e em no na nos nas para pra por com sem que qual quais
como onde quando ao aos se ser sao foi foram tem ter ha nos voce vc meu minha meus minhas seu sua isso isto esse
essa este esta sobre ja mais muito the of and to in for on with is are what which how""".split())


def tokens(s):
    return [t for t in norm(s).split() if t not in STOP and len(t) > 1]


def casa(a, b):
    if a == b:
        return True
    curto, longo = (a, b) if len(a) <= len(b) else (b, a)
    return len(curto) >= 4 and longo.startswith(curto[:-1] if len(curto) > 4 else curto)


def buscar(consulta, docs, reg, limite=8, tipo=None):
    q = tokens(consulta)
    ids_q = set(re.findall(rf"(?:IMP-{COD}-\d{{4}}|ADR-\d{{4}}|APR-\d{{4}}|{COD}-{COD}-\d{{4}})", consulta.upper()))
    res = []
    for d in docs:
        if d.erro or not d.id or (tipo and d.tipo != tipo):
            continue
        campos = [
            (tokens(d.meta.get("titulo") or ""), 3.0),
            (tokens(" ".join(str(x) for x in (d.meta.get("sinonimos") or []))), 3.0),
            (tokens(str(d.meta.get("tema") or "")), 2.0),
        ]
        sub = str(d.meta.get("subcategoria") or "")
        cat = str(d.meta.get("categoria") or "")
        info_s = reg.get("subcategorias", {}).get(sub, {})
        info_c = reg.get("categorias", {}).get(cat, {})
        campos.append((tokens(" ".join([sub, info_s.get("nome", "")] + info_s.get("sinonimos", []))), 2.0))
        campos.append((tokens(" ".join([cat, info_c.get("nome", "")] + info_c.get("sinonimos", []))), 1.5))
        campos.append((tokens(" ".join(str(e.get("titulo") or "") for e in d.etapas()) + " " + str(d.meta.get("galho") or "")), 1.0))
        campos.append((list(dict.fromkeys(tokens(d.corpo[:4000]))), 0.5))
        nota = 100.0 if d.id in ids_q else 0.0
        for t in q:
            nota += max([peso for toks, peso in campos if any(casa(t, x) for x in toks)] or [0])
        if nota > 0:
            if d.meta.get("status") in ("obsoleta", "substituida", "rejeitada", "descartado") and d.id not in ids_q:
                nota *= 0.3
            res.append((nota, d))
    res.sort(key=lambda x: (-x[0], x[1].id))
    return res[:limite]


# ---------------------------------------------------------------- comandos: cadastro

def parecido(nome, sinonimos, secao_reg):
    novos = {norm(nome)} | {norm(s) for s in sinonimos}
    novos.discard("")
    novos_ord = {" ".join(sorted(x.split())) for x in novos}
    for cod, info in secao_reg.items():
        exist = {norm(info.get("nome", ""))} | {norm(s) for s in info.get("sinonimos", [])}
        exist.discard("")
        exist_ord = {" ".join(sorted(x.split())) for x in exist}
        if novos & exist or novos_ord & exist_ord:
            return cod, "mesmo nome ou sinônimo"
        for a in novos:
            for b in exist:
                if difflib.SequenceMatcher(None, a, b).ratio() >= 0.85:
                    return cod, f"'{a}' é parecido com '{b}'"
    return None, None


def cmd_cadastro(a, secao_reg):
    reg = carregar_registro()
    if a.acao == "listar" or a.codigo is None:
        for cod in sorted(reg[secao_reg]):
            info = reg[secao_reg][cod]
            print(f"{cod}  {info.get('nome')}  ({', '.join(info.get('sinonimos', []))})")
        return 0
    cod = a.codigo.upper()
    if not re.fullmatch(COD, cod):
        falhar(f"código '{cod}' inválido: use 2 a 5 letras/números maiúsculos começando por letra")
    if cod in RESERVADOS:
        falhar(f"código {cod} é reservado")
    if cod in reg[secao_reg]:
        falhar(f"{cod} já existe: {reg[secao_reg][cod].get('nome')}")
    if not a.nome:
        falhar("informe o nome, ex.: ctx subcategoria add SEG \"Segurança\"")
    sin = lista_csv(a.sinonimos)
    outro, motivo = parecido(a.nome, sin, reg[secao_reg])
    if outro and not a.forcar:
        falhar(f"já existe {outro} ({reg[secao_reg][outro].get('nome')}): {motivo}. Use {outro}, ou --forcar se for mesmo diferente.")
    reg[secao_reg][cod] = {"nome": a.nome, "sinonimos": sin}
    salvar_registro(reg)
    escrever_indices(carregar_docs(), reg)
    print(f"{secao_reg[:-1]} {cod} · {a.nome} cadastrada.")
    return 0


def cmd_novo(a):
    docs = carregar_docs()
    reg = carregar_registro()
    ids = mapa_ids(docs)
    refs = lista_csv(getattr(a, "refs", None))
    for x in refs:
        if x not in ids:
            falhar(f"refs: {x} não existe")
    if a.tipo == "caracteristica":
        cat, sub = a.categoria.upper(), a.subcategoria.upper()
        if cat not in reg["categorias"]:
            falhar(f"categoria {cat} não cadastrada (ctx categoria add {cat} \"Nome\")")
        if sub not in reg["subcategorias"]:
            falhar(f"subcategoria {sub} não cadastrada (ctx subcategoria add {sub} \"Nome\")")
        did = proximo_id(f"{cat}-{sub}-", docs)
        destino = CAR / cat / sub / f"{did}-{slug(a.titulo)}.md"
        aplica = lista_csv(getattr(a, "aplica_em", None))
        meta = {"id": did, "tipo": "caracteristica", "categoria": cat, "subcategoria": sub, "tema": a.tema, "titulo": a.titulo,
                "importancia": a.importancia,
                **({"protegida": True} if getattr(a, "protegida", False) else {}),
                **({"sempre": True} if getattr(a, "sempre", False) else {}),
                **({"aplica_em": aplica} if aplica else {}),
                "status": "ativa", "substituida_por": None,
                "sinonimos": lista_csv(a.sinonimos), "refs": refs, "skills": lista_csv(a.skills), "criado": HOJE}
    elif a.tipo == "implantacao":
        sub = a.subcategoria.upper()
        if sub not in reg["subcategorias"]:
            falhar(f"subcategoria {sub} não cadastrada (ctx subcategoria add {sub} \"Nome\")")
        did = proximo_id(f"IMP-{sub}-", docs)
        destino = IMP / sub / f"{did}-{slug(a.titulo)}.md"
        etapas, n_top, n_mini = [], 0, 0
        for txt in a.etapa or []:
            mini = txt.lstrip().startswith(">")
            partes = [p.strip() for p in txt.lstrip().lstrip(">").split(" | ")]
            if mini:
                if n_top == 0:
                    falhar("mini-etapa ('> ...') precisa vir depois de uma etapa")
                n_mini += 1
                eid = f"{did}.{n_top}.{n_mini}"
            else:
                n_top, n_mini = n_top + 1, 0
                eid = f"{did}.{n_top}"
            e = {"id": eid, "titulo": partes[0], "status": "pendente", "teste": partes[1] if len(partes) > 1 else ""}
            m_ver = re.match(r"(?i)^(verificar|manual)\s*:\s*(.+)$", e["teste"])
            if m_ver:
                e["teste"], e["verificacao"] = "", m_ver.group(2).strip()
            if len(partes) > 2 and partes[2]:
                e["aceite"] = partes[2]
            etapas.append(e)
        deps = lista_csv(a.depende_de)
        for x in deps:
            if x not in ids or ids[x].tipo != "implantacao":
                falhar(f"depende_de: {x} não é uma implantação existente")
        if a.prazo and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.prazo):
            falhar("prazo deve estar no formato AAAA-MM-DD")
        escopo = lista_csv(getattr(a, "escopo", None))
        ti = getattr(a, "teste_integracao", None)
        meta = {"id": did, "tipo": "implantacao", "subcategoria": sub, "titulo": a.titulo,
                "galho": a.galho or f"{sub}-01", "importancia": a.importancia, "status": "pendente",
                **({"spike": True} if getattr(a, "spike", False) else {}),
                "marco": a.marco, "prazo": a.prazo, "depende_de": deps,
                **({"escopo": escopo} if escopo else {}),
                **({"teste_integracao": ti} if ti else {}),
                "refs": refs, "skills": lista_csv(a.skills), "criado": HOJE, "etapas": etapas}
    elif a.tipo == "decisao":
        did = proximo_id("ADR-", docs)
        destino = DEC / f"{did}-{slug(a.titulo)}.md"
        meta = {"id": did, "tipo": "decisao", "titulo": a.titulo, "status": a.status or "aceita",
                "subcategoria": a.subcategoria.upper() if a.subcategoria else None, "refs": refs, "criado": HOJE}
    else:
        if a.implantacao not in ids or ids[a.implantacao].tipo != "implantacao":
            falhar(f"implantação {a.implantacao} não existe")
        vr = lista_csv(a.vira_regra)
        for x in vr:
            if x not in ids:
                falhar(f"vira_regra: {x} não existe")
        did = proximo_id("APR-", docs)
        destino = APR / f"{did}-{slug(a.titulo)}.md"
        meta = {"id": did, "tipo": "aprendizado", "titulo": a.titulo, "implantacao": a.implantacao,
                "status": "virou_regra" if vr else "registrado", "vira_regra": vr, "refs": refs, "criado": HOJE}
    escrever(destino, "---\n" + montar_fm(meta) + "\n---\n\n" + modelo(a.tipo, a.titulo))
    escrever_indices(carregar_docs(), reg)
    print(f"{did} criado: {rel(destino)}")
    return 0


def cmd_etapa(a):
    if a.acao == "ativas":
        at = ler_ativas()
        if not at:
            print("Nenhuma etapa ativa.")
        for k, v in sorted(at.items()):
            print(f"{k} · implantação {v.get('implantacao')} · galho {v.get('galho')} · desde {v.get('inicio')}"
                  + (" · arquitetura (não trava)" if v.get("descoberta") else " · trava características"))
        return 0
    if a.acao == "liberar":
        at = ler_ativas()
        if a.alvo:
            at.pop(a.alvo, None)
        else:
            at = {}
        salvar_ativas(at)
        print("Liberado: as características podem ser editadas." if not travando() else f"Ainda ativas: {', '.join(sorted(travando()))}")
        return 0
    docs = carregar_docs()
    ids = mapa_ids(docs)
    if a.acao == "add":
        d = ids.get(a.alvo)
        if d is None or d.tipo != "implantacao":
            falhar(f"implantação {a.alvo} não existe")
        et = d.etapas()
        pai = None
        if a.dentro:
            pai = a.dentro if a.dentro.startswith(d.id) else f"{d.id}.{a.dentro}"
            if not any(str(x.get("id")) == pai for x in et):
                falhar(f"etapa {pai} não existe")
            if pai_etapa(pai):
                falhar("mini-etapas não têm mini-etapas: use a etapa (tópico) como --dentro")
            n = max([chave_etapa(x.get("id"))[1] for x in et if pai_etapa(x.get("id")) == pai] or [0]) + 1
            novo_id = f"{pai}.{n}"
        else:
            novo_id = f"{d.id}.{max([chave_etapa(x.get('id'))[0] for x in et] or [0]) + 1}"
        e = {"id": novo_id, "titulo": a.titulo, "status": "pendente", "teste": a.teste or ""}
        if a.verificacao:
            e["verificacao"] = a.verificacao
        if a.aceite:
            e["aceite"] = a.aceite
        if a.refs:
            refs = lista_csv(a.refs)
            for x in refs:
                if x not in ids:
                    falhar(f"refs: {x} não existe")
            e["refs"] = refs
        if getattr(a, "escopo", None):
            e["escopo"] = lista_csv(a.escopo)
        d.fm = fm_add_etapa(d.fm, e)
        if pai and any(str(x.get("id")) == pai and x.get("status") == "concluida" for x in et):
            d.fm = fm_set_etapa(d.fm, pai, "status", "em_andamento")
        if d.meta.get("status") == "concluida":
            d.fm = fm_set(d.fm, "status", "em_andamento")
            print(f"{d.id} estava concluída e foi reaberta.")
        d.salvar()
        print(f"{'Mini-etapa' if pai else 'Etapa'} {e['id']} criada em {d.id}.")
    elif a.acao == "editar":
        imp_id = imp_da_etapa(a.alvo)
        d = ids.get(imp_id or "")
        if d is None or not any(str(x.get("id")) == a.alvo for x in d.etapas()):
            falhar(f"etapa {a.alvo} não existe")
        mudancas = []
        for par_cv in a.campos:
            k, sep, v = par_cv.partition("=")
            k, v = k.strip(), v.strip()
            if not sep or k not in ("titulo", "teste", "verificacao", "aceite", "refs", "escopo"):
                falhar("use campo=valor com: titulo, teste, verificacao, aceite, refs ou escopo")
            if k == "refs":
                v = lista_csv(v)
                for x in v:
                    if x not in ids:
                        falhar(f"refs: {x} não existe")
            elif k == "escopo":
                v = lista_csv(v)
            d.fm = fm_set_etapa(d.fm, a.alvo, k, v)
            mudancas.append(f"{k}: {fmt(v)}")
        d.salvar()
        print(f"{a.alvo} atualizada: {'; '.join(mudancas)}")
    else:
        if a.status not in STATUS_ETAPA - {"concluida"}:
            falhar("use pendente, em_andamento ou bloqueada (para concluir, use ctx concluir)")
        imp_id = imp_da_etapa(a.alvo) or ""
        d = ids.get(imp_id)
        if d is None:
            falhar(f"implantação {imp_id} não existe")
        try:
            d.fm = fm_set_etapa(d.fm, a.alvo, "status", a.status)
        except KeyError:
            falhar(f"etapa {a.alvo} não existe")
        if a.status == "em_andamento" and d.meta.get("status") == "pendente":
            d.fm = fm_set(d.fm, "status", "em_andamento")
        d.salvar()
        print(f"{a.alvo}: {a.status}")
    escrever_indices(carregar_docs(), carregar_registro())
    return 0


def cmd_obsoleta(a):
    docs = carregar_docs()
    ids = mapa_ids(docs)
    velha, nova = ids.get(a.id), ids.get(a.por)
    if velha is None or velha.tipo != "caracteristica":
        falhar(f"característica {a.id} não existe")
    checar_trava(velha, a.forcar)
    checar_protegida(velha, a.aprovado)
    if nova is None or nova.tipo != "caracteristica" or nova.meta.get("status") != "ativa":
        falhar(f"{a.por} precisa ser uma característica ativa")
    velha.fm = fm_set(velha.fm, "status", "obsoleta")
    velha.fm = fm_set(velha.fm, "substituida_por", nova.id)
    sin = list(dict.fromkeys([str(x) for x in (nova.meta.get("sinonimos") or []) + (velha.meta.get("sinonimos") or [])]))
    if sin != [str(x) for x in (nova.meta.get("sinonimos") or [])]:
        if protegida(nova) and not a.aprovado:
            print(f"{nova.id} é protegida: os sinônimos de {velha.id} não foram copiados para ela (use --aprovado para copiar).")
        else:
            nova.fm = fm_set(nova.fm, "sinonimos", sin)
    motivo = f": {a.motivo}" if a.motivo else ""
    aprov = f" · aprovado: {a.aprovado}" if a.aprovado else ""
    velha.corpo = adicionar_na_secao(velha.corpo, "Histórico", f"- {HOJE} · obsoleta, substituída por {nova.id}{motivo}{aprov}")
    nova.corpo = adicionar_na_secao(nova.corpo, "Histórico", f"- {HOJE} · substitui {velha.id}{motivo}{aprov}")
    conferir_intactos([velha, nova])
    velha.salvar()
    nova.salvar()
    escrever_indices(carregar_docs(), carregar_registro())
    print(f"{velha.id} agora é obsoleta e aponta para {nova.id}.\n")
    return imprimir_impacto(velha.id)


# ---------------------------------------------------------------- comandos: trabalho

def cmd_indexar(a):
    total, mudou = escrever_indices(carregar_docs(), carregar_registro())
    print(f"Índices: {total} arquivos, {mudou} atualizados.")
    return 0


def protegidas_sem_aprovacao():
    """Pre-commit: característica protegida que mudou (fora do Histórico) sem linha nova 'aprovado:' no Histórico.
    Vale para qualquer ferramenta (Claude Code, Cursor, Antigravity, edição à mão), porque roda no git."""
    if not em_git():
        return []
    code, out = git("diff", "--cached", "--name-status", "--no-renames", "-z")
    if code != 0:
        return []
    partes, problemas, base = out.split("\0"), [], rel(CAR) + "/"
    for i in range(0, len(partes) - 1, 2):
        st, f = partes[i], partes[i + 1]
        if not f.startswith(base) or not f.lower().endswith(".md"):
            continue
        c1, velho = git("show", f"HEAD:{f}")
        if c1 != 0:
            continue
        velho = velho.replace("\r\n", "\n")
        fm_v, corpo_v, _ = separar(velho)
        try:
            meta_v = parse_yaml(fm_v)
        except ValueError:
            continue
        if meta_v.get("protegida") is not True:
            continue
        cid = meta_v.get("id") or f
        if st.startswith("D"):
            problemas.append(f"{f}: {cid} é protegida e foi apagada. Para tirar uma regra de uso: "
                             f"ctx obsoleta {cid} --por <ID> --aprovado \"...\"")
            continue
        c2, novo = git("show", f":{f}")
        if c2 != 0:
            continue
        novo = novo.replace("\r\n", "\n")
        novas = [l for l in texto_secao(separar(novo)[1], "Histórico").split("\n") if l.strip()]
        perdidas = []
        for l in (x for x in texto_secao(corpo_v, "Histórico").split("\n") if x.strip()):
            if l in novas:
                novas.remove(l)
            else:
                perdidas.append(l)
        if perdidas:
            problemas.append(f"{f}: o Histórico de {cid} (protegida) perdeu ou teve linhas alteradas, e ele só cresce. "
                             f"Linha antiga: {perdidas[0][:90]}")
            continue
        if sem_historico(novo) == sem_historico(velho):
            continue
        if not any(re.search(r"\baprovad[oa]\s*:", l, re.I) for l in novas):
            problemas.append(f"{f}: {cid} é protegida e mudou sem aprovação registrada. Aplique pelo ctx com --aprovado "
                             "(conteudo, editar, obsoleta ou concluir) ou acrescente no Histórico a linha "
                             "'- AAAA-MM-DD · o que mudou · aprovado: quem aprovou'")
    return problemas


def cmd_validar(a):
    docs = carregar_docs()
    reg = carregar_registro()
    if a.hook_git and (CTX / ".estado" / "migrando").exists():
        return 0
    erros, avisos = validar(docs, reg, verificar_indices=not (a.hook or a.hook_git))
    if a.hook_git:
        erros += protegidas_sem_aprovacao()
    destino = sys.stderr if (a.hook or a.hook_git) else sys.stdout
    if erros:
        print(f"{len(erros)} erro(s):", file=destino)
        for e in erros:
            print(f"- {e}", file=destino)
    if avisos and not (a.hook or a.hook_git or a.sem_avisos):
        print(f"{len(avisos)} aviso(s):")
        for e in avisos:
            print(f"- {e}")
    if not erros and not (a.hook or a.hook_git):
        print(f"Validação OK: {len(docs)} MDs, sem erros.")
    if erros:
        return 2 if a.hook else 1
    return 0


def cmd_buscar(a):
    docs = carregar_docs()
    res = buscar(a.consulta, docs, carregar_registro(), a.limite, a.tipo)
    if not res:
        print("Nada encontrado. Tente sinônimos ou veja contexto/indices/README.md.")
        return 0
    for nota, d in res:
        extra = f" · {d.meta.get('status')}"
        if d.meta.get("substituida_por"):
            extra += f" -> use {d.meta.get('substituida_por')}"
        print(f"{d.id}  {d.meta.get('titulo')}  [{d.tipo}{extra}]  {rel(d.path)}")
    return 0


def limpar(corpo):
    """Tira comentários de instrução e seções vazias: o pacote leva só conteúdo."""
    corpo = re.sub(r"<!--.*?-->", "", corpo, flags=re.S)
    blocos, atual = [], []
    for l in corpo.split("\n"):
        if re.match(r"^#{2,6}\s", l) and atual:
            blocos.append(atual)
            atual = []
        atual.append(l)
    blocos.append(atual)
    saida = []
    for b in blocos:
        if re.match(r"^#{2,6}\s", b[0]) and not any(x.strip() and x.strip() not in ("-", "*") for x in b[1:]):
            continue
        saida.append("\n".join(b))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(saida)).strip()


def cmd_rastrear(a):
    """Liga código, etapas, implantações e regras nos dois sentidos."""
    if not em_git():
        falhar("o projeto não está no git")
    docs = carregar_docs()
    ids = mapa_ids(docs)
    cpe = commits_por_etapa()
    alvo = a.alvo
    if alvo in ids or RE_ETAPA_ID.match(alvo):
        d, etapa = localizar_etapa(alvo, ids)
        etapas = [etapa] if etapa else d.etapas()
        print(f"{d.id} · {d.meta.get('titulo')}")
        print(f"Regras e decisões usadas: {', '.join(str(x) for x in (d.meta.get('refs') or [])) or 'nenhuma'}")
        for e in etapas:
            lst = cpe.get(str(e.get("id")), [])
            print(f"\n{e.get('id')} · {e.get('titulo')} · {e.get('status')}")
            if not lst:
                print("  sem commit" + (" (migrada)" if e.get("migrada") else ""))
            for h, assunto in lst:
                arquivos = [f for f in git("show", "--name-only", "--format=", h)[1].splitlines() if f.strip()]
                print(f"  {h} {assunto}")
                for f in arquivos[:15]:
                    print(f"    {f}")
        return 0
    caminho = Path(alvo)
    caminho = caminho if caminho.is_absolute() else (Path.cwd() / caminho)
    code, out = git("log", "--no-merges", "--format=%H%x1f%s%x1f%b%x1e", "--", rel(caminho))
    if code != 0 or not out.strip():
        falhar(f"nenhum commit encontrado para {alvo}")
    print(f"Histórico de {rel(caminho)} (do mais recente ao mais antigo):")
    for reg in out.split("\x1e"):
        partes = reg.strip("\n").split("\x1f")
        if len(partes) < 3:
            continue
        etapas = re.findall(r"^Etapa:\s*(\S+)\s*$", partes[2], re.M)
        if not etapas:
            print(f"  {partes[0][:10]} {partes[1]} · fora do fluxo (sem etapa)")
            continue
        for eid in etapas:
            imp = ids.get(imp_da_etapa(eid) or "")
            refs = ", ".join(str(x) for x in (imp.meta.get("refs") or [])) if imp else "?"
            print(f"  {partes[0][:10]} {partes[1]} · etapa {eid} · implantação {imp.id if imp else '?'} · regras: {refs or 'nenhuma'}")
    print("\nPara a linha exata: git blame <arquivo>, depois ctx rastrear <ETAPA> no commit encontrado.")
    return 0


def localizar_etapa(alvo, ids):
    imp_id = imp_da_etapa(alvo) or alvo
    d = ids.get(imp_id)
    if d is None or d.tipo != "implantacao":
        falhar(f"implantação {imp_id} não existe")
    etapa = None
    if imp_id != alvo:
        etapa = next((e for e in d.etapas() if str(e.get("id")) == alvo), None)
        if etapa is None:
            falhar(f"etapa {alvo} não existe")
    return d, etapa


def cmd_pacote(a):
    docs = carregar_docs()
    reg = carregar_registro()
    ids = mapa_ids(docs)
    d, etapa = localizar_etapa(a.alvo, ids)
    out = [f"# Pacote: {a.alvo}", ""]
    modo_txt = " · SPIKE (exploração)" if d.meta.get("spike") is True else ""
    out.append(f"Implantação: {d.id} · {d.meta.get('titulo')} · galho {d.meta.get('galho')} · importância {d.meta.get('importancia')} · {d.meta.get('status')}{modo_txt}")
    escopos = _escopo_efetivo(d, etapa)
    if escopos:
        out.append(f"Escopo de arquivos: {', '.join(escopos)}")
    if etapa:
        out.append(f"Etapa: {etapa.get('id')} · {etapa.get('titulo')} · {etapa.get('status')}")
        pai = pai_etapa(etapa.get("id"))
        if pai:
            pe = next((x for x in d.etapas() if str(x.get("id")) == pai), None)
            out.append(f"Tópico: {pai} · {pe.get('titulo') if pe else ''}")
        if etapa.get("aceite"):
            out.append(f"Critério de aceite: {etapa.get('aceite')}")
        if etapa.get("teste"):
            out.append(f"Teste: `{etapa.get('teste')}`")
        if etapa.get("verificacao"):
            out.append(f"Verificação: {etapa.get('verificacao')}")
        if not etapa.get("teste") and not etapa.get("verificacao"):
            if d.meta.get("spike") is True:
                out.append("Verificação (spike): ao concluir, informe o resultado com --verificado \"hipótese validada/descartada: ...\".")
            else:
                out.append("Teste: nenhum definido. Defina um teste (ou verificação) antes de concluir.")
    else:
        for e in d.etapas():
            out.append(f"- {e.get('id')} · {e.get('titulo')} · {e.get('status')}")
    if d.meta.get("skills"):
        out.append(f"Skills indicadas: {', '.join(str(s) for s in d.meta.get('skills'))}")
    out += ["", f"## Implantação ({rel(d.path)})", "", limpar(d.corpo), ""]
    refs, origem_refs = refs_da_etapa(d, etapa)
    invariantes, por_escopo = regras_automaticas(d, etapa, ids)
    motivos_auto = dict(invariantes + por_escopo)
    alvos_delta = [dl["alvo"] for dl in deltas(d) if dl["alvo"] not in refs]
    vistos = set()
    grupos = (
        ("Invariantes globais (sempre: true)", [x for x, _ in invariantes]),
        ("Características aplicadas automaticamente por escopo (aplica_em)", [x for x, _ in por_escopo]),
        (f"Características e decisões referenciadas ({origem_refs})", refs),
        ("Características que esta implantação altera", alvos_delta),
    )
    for titulo, grupo in grupos:
        itens = [x for x in grupo if x not in vistos]
        if not itens:
            continue
        out += [f"## {titulo}", ""]
        for x in itens:
            vistos.add(x)
            c = ids.get(x)
            if c is None:
                out += [f"### {x} (não encontrado)", ""]
                continue
            nota = ""
            if x in motivos_auto and motivos_auto[x] != "sempre":
                nota += f" · {motivos_auto[x]}"
            if c.meta.get("status") == "obsoleta":
                s = ids.get(str(c.meta.get("substituida_por")))
                nota = f" · OBSOLETA, use {c.meta.get('substituida_por')}"
                if s is not None and s.id not in vistos:
                    vistos.add(s.id)
                    out += [f"### {s.id} · {s.meta.get('titulo')} ({rel(s.path)}) · substitui {x}", "", limpar(s.corpo), ""]
                    continue
            if protegida(c):
                nota += " · PROTEGIDA: só muda com aprovação explícita da pessoa"
            out += [f"### {c.id} · {c.meta.get('titulo')} ({rel(c.path)}){nota}", "", limpar(c.corpo), ""]
    sugs = sugestoes_refs(d, etapa, docs, reg, vistos)
    if sugs:
        out += ["## Possíveis regras relacionadas fora das refs", "",
                "<!-- Pré-checagem determinística: se alguma se aplicar, inclua em refs ou use aplica_em. -->"]
        for c, _ in sugs:
            out.append(f"- {c.id} · {c.meta.get('titulo')} ({rel(c.path)})")
        out.append("")
    texto = "\n".join(out).rstrip() + "\n"
    texto += f"\n<!-- ~{len(texto) // 4} tokens -->\n"
    if etapa and etapa.get("status") != "concluida" and not a.consulta:
        at = ler_ativas()
        eid = str(etapa.get("id"))
        if eid not in at:
            at[eid] = {"implantacao": d.id, "galho": str(d.meta.get("galho")),
                       "descoberta": bool(d.meta.get("descoberta")),
                       "inicio": datetime.datetime.now().isoformat(timespec="seconds"),
                       "sujos": arquivos_sujos() if em_git() else [],
                       "pacote": sorted(vistos)}
            salvar_ativas(at)
        elif not set(vistos) <= set(at[eid].get("pacote", [])):
            # o concluir confere os arquivos tocados contra o que o pacote trouxe de fato
            at[eid]["pacote"] = sorted(set(at[eid].get("pacote", [])) | set(vistos))
            salvar_ativas(at)
        if not d.meta.get("descoberta"):
            texto += ("\nEtapa ativa: as características ficam travadas até o ctx concluir. "
                      "Mudanças em regras vão em 'Mudanças em características' da implantação.\n")
    print(texto)
    return 0


def deps_abertas(d, ids):
    deps = d.meta.get("depende_de") or []
    if not isinstance(deps, list):
        return []
    return [str(x) for x in deps if str(x) in ids and ids[str(x)].meta.get("status") != "concluida"]


def pendentes(docs, galho=None):
    """Retorna (prontas, aguardando): etapas que podem começar e implantações travadas por dependências."""
    ids = mapa_ids(docs)
    lista, aguardando = [], []
    for d in ids.values():
        if d.tipo != "implantacao" or d.meta.get("status") in ("concluida", "bloqueada"):
            continue
        if galho and str(d.meta.get("galho")) != galho:
            continue
        e = _proxima_etapa(d)
        if not e:
            continue
        abertas = deps_abertas(d, ids)
        if abertas:
            aguardando.append((d, abertas))
            continue
        imp = d.meta.get("importancia") if isinstance(d.meta.get("importancia"), int) else 9
        lista.append(((0 if e.get("status") == "em_andamento" else 1, imp, str(d.meta.get("prazo") or "9999"),
                       str(d.meta.get("galho")), d.id), d, e))
    lista.sort(key=lambda x: x[0])
    return lista, aguardando


def cmd_proxima(a):
    lista, aguardando = pendentes(carregar_docs(), a.galho)
    if not lista:
        print("Nenhuma etapa pronta para começar.")
    for _, d, e in lista[: (10 if a.todas else 1)]:
        print(f"{e.get('id')} · {e.get('titulo')} · {e.get('status')}  (implantação {d.id} · galho {d.meta.get('galho')} · importância {d.meta.get('importancia')})")
    if a.todas and aguardando:
        print("\nAguardando dependências:")
        for d, abertas in aguardando:
            print(f"  {d.id} {d.meta.get('titulo')} · espera {', '.join(abertas)}")
    if lista:
        print(f"\nPróximo passo: python contexto/ctx.py pacote {lista[0][2].get('id')}")
    return 0


def cmd_status(a):
    docs = carregar_docs()
    imps = [d for d in docs if not d.erro and d.tipo == "implantacao"]
    cars = [d for d in docs if not d.erro and d.tipo == "caracteristica"]
    print(f"{len(cars)} características · {len(imps)} implantações · "
          f"{sum(1 for d in docs if d.tipo == 'decisao')} decisões · {sum(1 for d in docs if d.tipo == 'aprendizado')} aprendizados")
    for g, ds in galhos(imps):
        if a.galho and g != a.galho:
            continue
        c = sum(_progresso(d)[0] for d in ds)
        t = sum(_progresso(d)[1] for d in ds)
        print(f"\nGalho {g}: {c}/{t} etapas")
        for d in ds:
            cc, tt = _progresso(d)
            prox = _proxima_etapa(d)
            px = f" · próxima: {prox.get('id')} {prox.get('titulo')}" if prox and d.meta.get("status") != "concluida" else ""
            print(f"  {d.id} {d.meta.get('titulo')} · {d.meta.get('status')} · {cc}/{tt}{px}")
    return 0


PADROES_ERRO = ((r"\b\w*(Error|Exception)\b", 0), (r"\bFAIL(ED)?\b", 0), (r"\b(erro|falh\w*|fail\w*)\b", re.I))


def assinatura_erro(saida):
    """A linha que melhor resume o erro, sem números nem caminhos: agrupa falhas iguais entre etapas."""
    linhas = [l.strip() for l in (saida or "").splitlines() if l.strip()]
    linhas = [l for l in linhas if not re.match(r"^[=\-*\s]*\d+ (failed|passed|errors?)\b", l, re.I)]
    chave = ""
    for pad, flags in PADROES_ERRO:
        chave = next((l for l in reversed(linhas) if re.search(pad, l, flags)), "")
        if chave:
            break
    if not chave and linhas:
        chave = linhas[-1]
    s = re.sub(r"\S*[\\/]\S*", "<arq>", chave.lower())
    s = re.sub(r"\d+", "N", s)
    return re.sub(r"\s+", " ", s).strip()[:140]


def registrar_falha(etapa, teste, codigo, saida):
    """Guarda a falha em contexto/.estado/falhas.jsonl (local, fora do git) para a consolidação."""
    try:
        FALHAS.parent.mkdir(parents=True, exist_ok=True)
        r = {"data": HOJE, "hora": datetime.datetime.now().isoformat(timespec="seconds"), "etapa": etapa,
             "teste": teste, "codigo": codigo, "assinatura": assinatura_erro(saida), "saida": (saida or "")[-800:]}
        with open(FALHAS, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    except OSError:
        pass


def ler_falhas(desde=None):
    if not FALHAS.exists():
        return []
    out = []
    for l in FALHAS.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if isinstance(r, dict) and (desde is None or str(r.get("data") or "") >= desde):
            out.append(r)
    return out


def aplicar_deltas(imp, ids, simular=False, aprovado=None):
    """Aplica as linhas de 'Mudanças em características' ainda não aplicadas."""
    pend = [dl for dl in deltas(imp) if not dl["aplicada"]]
    tocados = {}
    for dl in pend:
        c = ids.get(dl["alvo"])
        if c is None or c.tipo != "caracteristica":
            raise ValueError(f"mudança aponta para {dl['alvo']}, que não é característica")
        if protegida(c) and not (aprovado or "").strip():
            raise ValueError(f"{c.id} é protegida: a mudança '{dl['op']}: {dl['texto']}' precisa de aprovação explícita da pessoa. "
                             "Mostre a mudança, peça a aprovação e conclua com --aprovado \"quem aprovou e o quê\"")
        corpo = tocados.get(c.id, c.corpo)
        if dl["op"] == "ADICIONAR":
            corpo = adicionar_na_secao(corpo, "Conteúdo", f"- {dl['texto']}")
        else:
            novo = remover_da_secao(corpo, "Conteúdo", dl["texto"])
            if novo is None:
                raise ValueError(f"{c.id}: não achei em '## Conteúdo' o item a remover: {dl['texto']}")
            corpo = novo
        extra = f" · aprovado: {aprovado.strip()}" if protegida(c) else ""
        corpo = adicionar_na_secao(corpo, "Histórico", f"- {HOJE} · {imp.id} · {dl['op']}: {dl['texto']}{extra}")
        tocados[c.id] = corpo
    if simular:
        return pend
    conferir_intactos([ids[cid] for cid in tocados] + [imp])
    linhas = imp.corpo.split("\n")
    for dl in pend:
        linhas[dl["linha"]] = re.sub(r"^(\s*[-*]\s+)", rf"\g<1>[aplicada {HOJE}] ", linhas[dl["linha"]], count=1)
    imp.corpo = "\n".join(linhas)
    for cid, corpo in tocados.items():
        ids[cid].corpo = corpo
        ids[cid].salvar()
    return pend


def cmd_concluir(a):
    docs = carregar_docs()
    reg = carregar_registro()
    erros, _ = validar(docs, reg, verificar_indices=False)
    if erros:
        print("Corrija os erros de validação antes de concluir:", file=sys.stderr)
        for e in erros:
            print(f"- {e}", file=sys.stderr)
        return 1
    ids = mapa_ids(docs)
    d, etapa = localizar_etapa(a.etapa, ids)
    if etapa is None:
        falhar("informe a etapa, ex.: ctx concluir IMP-BD-0001.2")
    if etapa.get("status") == "concluida":
        falhar(f"{a.etapa} já está concluída")
    abertos = [str(x.get("id")) for x in d.etapas() if pai_etapa(x.get("id")) == a.etapa and x.get("status") != "concluida"]
    if abertos:
        falhar(f"conclua antes as mini-etapas: {', '.join(abertos)}")
    if all(x.get("status") == "concluida" for x in d.etapas() if str(x.get("id")) != a.etapa):
        try:
            aplicar_deltas(d, ids, simular=True, aprovado=a.aprovado)
        except ValueError as e:
            falhar(f"{e}. Nada foi alterado (o teste nem rodou).")
    if etapa.get("teste"):
        print(f"Rodando teste: {etapa.get('teste')}")
        try:
            r = subprocess.run(str(etapa.get("teste")), shell=True, cwd=RAIZ, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=a.timeout)
            saida = ((r.stdout or "") + (r.stderr or "")).strip()
            codigo = r.returncode
        except subprocess.TimeoutExpired:
            saida, codigo = f"tempo esgotado ({a.timeout}s)", 1
        if saida:
            print("\n".join(saida.splitlines()[-40:]))
        if codigo != 0:
            registrar_falha(a.etapa, str(etapa.get("teste")), codigo, saida)
            print(f"\nTeste falhou (código {codigo}). A etapa continua aberta. "
                  f"A falha foi registrada em {rel(FALHAS)}: a consolidação usa isso para achar problemas repetidos.")
            return 1
        print("Teste passou.")
    elif etapa.get("verificacao"):
        if not a.verificado:
            falhar(f"esta etapa não tem teste automático. Faça a verificação ('{etapa.get('verificacao')}') e confirme com --verificado \"o que foi conferido\"")
    elif not a.verificado:
        falhar("a etapa não tem teste nem verificação. Defina um teste (campo teste) ou confirme com --verificado \"o que foi conferido\"")

    # relê: o teste pode ter levado minutos, e outra sessão pode ter gravado nos MDs nesse meio-tempo
    docs = carregar_docs()
    ids = mapa_ids(docs)
    d, etapa = localizar_etapa(a.etapa, ids)
    if etapa is None or etapa.get("status") == "concluida":
        falhar(f"{a.etapa} foi concluída por outra sessão enquanto o teste rodava. Nada foi alterado.")
    d.fm = fm_set_etapa(d.fm, a.etapa, "status", "concluida")
    d.fm = fm_set_etapa(d.fm, a.etapa, "concluida_em", HOJE)
    if a.verificado:
        d.fm = fm_set_etapa(d.fm, a.etapa, "verificado", a.verificado)
    d.recarregar_meta()
    terminou = all(e.get("status") == "concluida" for e in d.etapas())
    aplicadas = []
    if terminou:
        try:
            aplicadas = aplicar_deltas(d, ids, aprovado=a.aprovado)
        except ValueError as e:
            falhar(f"{e}. Nada foi alterado.")
        d.fm = fm_set(d.fm, "status", "concluida")
        d.fm = fm_set(d.fm, "concluida_em", HOJE)
    elif d.meta.get("status") == "pendente":
        d.fm = fm_set(d.fm, "status", "em_andamento")
    d.salvar()
    at = ler_ativas()
    info_ativa = at.pop(a.etapa, None)
    if info_ativa is not None:
        salvar_ativas(at)
    sujos_antes = set(info_ativa.get("sujos", [])) if info_ativa and "sujos" in info_ativa else None
    escrever_indices(carregar_docs(), reg)
    print(f"{a.etapa} concluída.")
    for dl in aplicadas:
        print(f"Mudança aplicada em {dl['alvo']}: {dl['op']} {dl['texto']}")

    if a.sem_commit or not em_git():
        if not em_git():
            print("Projeto fora do git: commit não feito.")
    else:
        atuais = arquivos_sujos()
        alterados_etapa = [p for p in atuais if sujos_antes is None or p not in sujos_antes]
        cod_alterados = [p for p in alterados_etapa if not _norm_caminho(p).startswith("contexto/")]
        escopos = _escopo_efetivo(d, etapa)
        if escopos and cod_alterados:
            fora = [p for p in cod_alterados if not any(_casa_caminho(p, esc) for esc in escopos)]
            if fora:
                print(f"Aviso de escopo: arquivos fora de {', '.join(escopos)}: {', '.join(fora[:8])}")
        contratos = reg.get("contratos") or []
        if contratos and cod_alterados:
            tocou_contrato = [p for p in cod_alterados if any(_casa_caminho(p, c) for c in contratos)]
            if tocou_contrato:
                print(f"Aviso de contrato compartilhado: {', '.join(tocou_contrato[:8])}. "
                      "Integre na branch principal antes de paralelizar outros galhos dependentes.")
        no_pacote = info_ativa.get("pacote") if info_ativa else None
        for c, tocados in regras_por_caminho_fora_do_pacote(d, etapa, ids, cod_alterados, no_pacote):
            print(f"Aviso de regra: {c.id} ({c.meta.get('titulo')}) vale para {', '.join(tocados[:5])} pelo aplica_em, "
                  "mas não estava no pacote. Confira se a etapa respeitou a regra; se o galho mexe nessa pasta, inclua-a no escopo.")
        if sujos_antes is None:
            git("add", "-A")
        else:
            novos_sujos = [p for p in atuais if p not in sujos_antes]
            obrig = [rel(d.path), rel(IDX)] + [rel(ids[dl["alvo"]].path) for dl in aplicadas if dl["alvo"] in ids]
            git("add", "-A", "--", *sorted(set(novos_sujos + obrig)))
            ainda = sorted(p for p in atuais if p in sujos_antes)
            if ainda:
                print(f"Fora deste commit (já estavam alterados antes da etapa): {', '.join(ainda[:8])}")
        trailer = f"Etapa: {a.etapa}" + (f"\nAprovado: {a.aprovado}" if a.aprovado else "")
        code, out = git("commit", "-m", f"{a.etapa}: {etapa.get('titulo')}", "-m", trailer)
        if code != 0:
            print(f"O status foi atualizado, mas o commit falhou:\n{out.strip()}\nCorrija e faça o commit com a linha 'Etapa: {a.etapa}' na mensagem.")
            return 1
        print(f"Commit feito: {git('rev-parse', '--short', 'HEAD')[1].strip()}  (Etapa: {a.etapa})")
    if terminou:
        if d.meta.get("spike") is True:
            print(f"\nSpike {d.id} concluído. Se a hipótese foi validada, promova o que fica para características e implantações formais; "
                  f"se descartada, registre o porquê num ADR:\n  python contexto/ctx.py novo decisao --titulo \"...\"")
        else:
            print(f"\nImplantação {d.id} concluída. Registre o que aprendeu:\n"
                  f"  python contexto/ctx.py novo aprendizado --implantacao {d.id} --titulo \"...\"")
            if d.meta.get("teste_integracao"):
                print(f"Ao fechar o galho {d.meta.get('galho')}, rode o portão de integração:\n"
                      f"  python contexto/ctx.py galho integrar {d.meta.get('galho')}")
        lembrar_consolidacao(carregar_docs())
    return 0


def imprimir_impacto(alvo):
    docs = carregar_docs()
    ids = mapa_ids(docs)
    if alvo not in ids:
        falhar(f"{alvo} não existe")
    alvo_doc = ids[alvo]
    abertas, fechadas, outros = [], [], []
    for d in ids.values():
        motivos = []
        if alvo in [str(x) for x in (d.meta.get("refs") or [])]:
            motivos.append("refs")
        if d.tipo == "implantacao" and any(alvo in [str(x) for x in (e.get("refs") or [])]
                                           for e in d.etapas() if isinstance(e.get("refs"), list)):
            motivos.append("refs de etapa")
        if d.tipo == "implantacao" and any(dl["alvo"] == alvo for dl in deltas(d)):
            motivos.append("altera")
        if d.tipo == "implantacao" and alvo_doc.tipo == "caracteristica":
            mot_auto = regra_aplica_em(alvo_doc, d)
            if not mot_auto:
                for e in d.etapas():
                    mot_auto = regra_aplica_em(alvo_doc, d, e)
                    if mot_auto:
                        break
            if mot_auto and mot_auto not in motivos:
                motivos.append(mot_auto)
        if alvo in [str(x) for x in (d.meta.get("vira_regra") or [])]:
            motivos.append("vira_regra")
        if str(d.meta.get("substituida_por") or "") == alvo:
            motivos.append("substituída por ela")
        if not motivos:
            continue
        linha = f"  {d.id} {d.meta.get('titulo')} · {d.meta.get('status')} · {', '.join(motivos)}"
        if d.tipo == "implantacao":
            (fechadas if d.meta.get("status") == "concluida" else abertas).append(linha)
        else:
            outros.append(linha)
    print(f"Impacto de {alvo} · {ids[alvo].meta.get('titulo')}")
    if not (abertas or fechadas or outros):
        print("  Nada depende dela.")
    if abertas:
        print("Implantações abertas (o pacote já traz a versão atual):")
        print("\n".join(abertas))
    if fechadas:
        print("Implantações concluídas (reavalie; se precisar, adicione uma etapa com ctx etapa add <IMP> --titulo ...):")
        print("\n".join(fechadas))
    if outros:
        print("Outros MDs:")
        print("\n".join(outros))
    return 0


def cmd_impacto(a):
    rc = imprimir_impacto(a.id)
    if not a.reavaliar:
        return rc
    docs = carregar_docs()
    ids = mapa_ids(docs)
    alvo = ids[a.id]
    atual = str(alvo.meta.get("substituida_por")) if alvo.meta.get("status") == "obsoleta" and alvo.meta.get("substituida_por") else a.id
    reabertas = []
    for d in ids.values():
        if d.tipo != "implantacao" or d.meta.get("status") != "concluida":
            continue
        usa = (a.id in [str(x) for x in (d.meta.get("refs") or [])]
               or any(dl["alvo"] == a.id for dl in deltas(d))
               or any(a.id in [str(x) for x in (e.get("refs") or [])] for e in d.etapas() if isinstance(e.get("refs"), list))
               or (alvo.tipo == "caracteristica" and (bool(regra_aplica_em(alvo, d))
                                                      or any(bool(regra_aplica_em(alvo, d, e)) for e in d.etapas()))))
        if not usa:
            continue
        et = d.etapas()
        n = max([chave_etapa(e.get("id"))[0] for e in et] or [0]) + 1
        teste = next((str(e.get("teste")) for e in reversed(et) if e.get("teste")), "")
        e = {"id": f"{d.id}.{n}", "titulo": f"Reavaliar conforme {atual}", "status": "pendente", "teste": teste,
             "aceite": f"A implantação segue a versão atual de {atual}", "refs": [atual]}
        if not teste:
            e["verificacao"] = f"Conferir o código desta implantação contra {atual}"
        d.fm = fm_add_etapa(d.fm, e)
        d.fm = fm_set(d.fm, "status", "em_andamento")
        d.fm = fm_set(d.fm, "concluida_em", None)
        d.corpo = adicionar_na_secao(d.corpo, "Histórico", f"- {HOJE} · reaberta para reavaliar conforme {atual}")
        d.salvar()
        reabertas.append(f"{e['id']} · {d.meta.get('titulo')}")
    escrever_indices(carregar_docs(), carregar_registro())
    print("\nReabertas com uma etapa de reavaliação:" if reabertas else "\nNenhuma implantação concluída para reabrir.")
    for x in reabertas:
        print(f"  {x}")
    return 0


def _log_git():
    """Todo o histórico numa chamada só ao git (mais novo primeiro): hash, data, autor, assunto, corpo e arquivos.

    Chamar o git por commit ou por arquivo custa caro: com 150 etapas, o resumo levava ~27 s."""
    code, out = git("-c", "core.quotepath=off", "log", "--no-merges", "--name-only",
                    "--format=%x1e%H%x1f%cs%x1f%an%x1f%s%x1f%b%x1f")
    if code != 0:
        return []
    log = []
    for bloco in out.split("\x1e")[1:]:
        partes = bloco.split("\x1f")
        if len(partes) < 6:
            continue
        log.append({"hash": partes[0].strip(), "data": partes[1].strip(), "autor": partes[2].strip(),
                    "assunto": partes[3].strip(), "corpo": partes[4],
                    "arquivos": [l.strip() for l in partes[5].splitlines() if l.strip()]})
    return log


def commits_reconciliados(docs=None, log=None):
    """Hashes curtos (7..40 hex) já reconciliados no Histórico dos MDs, em contexto/reconciliacoes/ ou em trailers git."""
    vistos = set()
    docs = carregar_docs() if docs is None else docs
    for d in docs:
        if d.erro:
            continue
        for l in linhas_secao(d.corpo, "Histórico"):
            for m in re.finditer(r"\breconciliad[oa]\s+([0-9a-f]{7,40})\b", l, re.I):
                vistos.add(m.group(1).lower())
    if REC.exists():
        reg_p = REC / "registro.md"
        if reg_p.exists():
            for m in re.finditer(r"\breconciliad[oa]\s+`?([0-9a-f]{7,40})`?", ler(reg_p), re.I):
                vistos.add(m.group(1).lower())
        for p in sorted(REC.glob("*.md")):
            if p.name == "registro.md":
                continue
            for l in ler(p).splitlines():
                if not l.strip().startswith("|"):
                    continue
                cols = [c.strip() for c in l.strip().strip("|").split("|")]
                if len(cols) >= 6 and norm(cols[-1]).startswith(("aplicada", "dispensada")):
                    for m in re.finditer(r"`?([0-9a-f]{7,40})`?", cols[1], re.I):
                        vistos.add(m.group(1).lower())
    if log is not None:
        corpos = [c["corpo"] for c in log]
    elif em_git():
        code, out = git("log", "--no-merges", "--format=%b")
        corpos = [out] if code == 0 else []
    else:
        corpos = []
    for corpo in corpos:
        for m in re.finditer(r"^Reconciliado:\s*([0-9a-f]{7,40})\b", corpo, re.M | re.I):
            vistos.add(m.group(1).lower())
    return vistos


def _ja_reconciliado(h_curto, vistos):
    h = str(h_curto or "").lower()
    return any(h.startswith(v) or v.startswith(h) for v in vistos if len(v) >= 7 and len(h) >= 7)


def fora_do_fluxo(docs=None, log=None, vistos=None):
    """Commits sem 'Etapa:' (ainda não reconciliados) que mexeram em arquivos de etapas concluídas.

    Para cada arquivo tocado por alguma etapa, os commits sem 'Etapa:' mais novos que o último commit de etapa nele."""
    log = _log_git() if log is None else log
    vistos = commits_reconciliados(docs, log) if vistos is None else vistos
    alvos, por_arquivo = {}, {}
    for c in log:
        etapas = re.findall(r"^Etapa:\s*(\S+)\s*$", c["corpo"], re.M)
        for f in c["arquivos"]:
            por_arquivo.setdefault(f, []).append(c)
            if etapas and not f.startswith("contexto/"):
                alvos.setdefault(f, set()).update(etapas)
    suspeitos = []
    for f, etapas in sorted(alvos.items()):
        for c in por_arquivo[f]:
            if re.search(r"^Etapa:\s*\S+", c["corpo"], re.M):
                break
            h10 = c["hash"][:10]
            if _ja_reconciliado(h10, vistos):
                continue
            suspeitos.append((f, h10, c["assunto"], ", ".join(sorted(etapas))))
    return suspeitos


def cmd_auditar(a):
    if not em_git():
        print("Projeto fora do git: nada para auditar.")
        return 0
    suspeitos = fora_do_fluxo()
    if not suspeitos:
        print("Nenhuma mudança fora do fluxo em arquivos de etapas concluídas.")
        return 0
    print("Commits sem 'Etapa:' que mexeram em arquivos de etapas concluídas:")
    for f, h, assunto, etapas in suspeitos:
        print(f"- {h} {assunto} · {f} · etapas: {etapas}")
    print("\nPara gerar um rascunho de reconciliação (com diff e regras afetadas): python contexto/ctx.py reconciliar")
    return 1


def ultima_alteracao(p):
    if em_git():
        code, out = git("log", "-1", "--format=%cs", "--", rel(p))
        if code == 0 and out.strip():
            return out.strip()
    return datetime.date.fromtimestamp(Path(p).stat().st_mtime).isoformat()


def candidatos_poda(ids, dias):
    """Características ativas que nada referencia e que não mudam há mais de `dias` dias: [(doc, data)]."""
    usados = set()
    imps_reais = [d for d in ids.values() if d.tipo == "implantacao" and not d.meta.get("descoberta")]
    for d in ids.values():
        usados.update(str(x) for x in (d.meta.get("refs") or []))
        usados.update(str(x) for x in (d.meta.get("vira_regra") or []))
        if d.meta.get("substituida_por"):
            usados.add(str(d.meta.get("substituida_por")))
        if d.tipo == "implantacao":
            usados.update(dl["alvo"] for dl in deltas(d))
            for e in d.etapas():
                if isinstance(e.get("refs"), list):
                    usados.update(str(x) for x in e.get("refs"))
        if d.tipo == "caracteristica" and d.meta.get("status") == "ativa":
            if d.meta.get("sempre") is True or (d.meta.get("aplica_em") and any(regra_aplica_em(d, imp) for imp in imps_reais)):
                usados.add(d.id)
    limite = (datetime.date.today() - datetime.timedelta(days=dias)).isoformat()
    cands = []
    for d in ids.values():
        if d.tipo == "caracteristica" and d.meta.get("status") == "ativa" and d.id not in usados:
            data = ultima_alteracao(d.path)
            if data <= limite:
                cands.append((d, data))
    return cands


def cmd_podar(a):
    docs = carregar_docs()
    reg = carregar_registro()
    ids = mapa_ids(docs)
    cands = [f"{d.id} {d.meta.get('titulo')} · sem uso · última alteração {data}" for d, data in candidatos_poda(ids, a.dias)]
    subs_usadas = {str(d.meta.get("subcategoria")) for d in ids.values()}
    vazias = [f"{c} {i.get('nome')}" for c, i in sorted(reg["subcategorias"].items()) if c not in subs_usadas]
    print(f"Características ativas sem nenhuma referência há mais de {a.dias} dias:")
    print("\n".join(f"- {c}" for c in cands) or "- nenhuma")
    print("\nSubcategorias cadastradas sem nenhum MD:")
    print("\n".join(f"- {v}" for v in vazias) or "- nenhuma")
    print("\nDecida para cada item: manter, juntar com outro ou tornar obsoleto. Nada foi alterado.")
    return 0


def cmd_testar_busca(a):
    if not TESTES_BUSCA.exists():
        falhar(f"crie {rel(TESTES_BUSCA)} com [{{\"pergunta\": \"...\", \"esperado\": [\"ID\"]}}]")
    casos = json.loads(TESTES_BUSCA.read_text(encoding="utf-8"))
    if not casos:
        print("Nenhum caso em testes-busca.json. Adicione perguntas reais com os IDs esperados.")
        return 0
    docs = carregar_docs()
    reg = carregar_registro()
    falhas = 0
    for c in casos:
        top = [d.id for _, d in buscar(c["pergunta"], docs, reg, limite=5)]
        ok = all(e in top for e in c.get("esperado", []))
        falhas += 0 if ok else 1
        print(f"{'OK    ' if ok else 'FALHOU'} {c['pergunta']} -> {', '.join(top) or 'nada'}"
              + ("" if ok else f" (esperado: {', '.join(c.get('esperado', []))})"))
    print(f"\n{len(casos) - falhas}/{len(casos)} perguntas acharam o esperado entre os 5 primeiros.")
    return 1 if falhas else 0


# ---------------------------------------------------------------- comandos: adaptação e visão geral

def cmd_editar(a):
    docs = carregar_docs()
    reg = carregar_registro()
    ids = mapa_ids(docs)
    d = ids.get(a.id)
    if d is None:
        falhar(f"{a.id} não existe")
    checar_trava(d, a.forcar)
    checar_protegida(d, a.aprovado)
    antes = ler(d.path)
    erros_antes = set(validar(docs, reg, verificar_indices=False)[0])
    mudancas = []
    for par in a.campos:
        k, sep, v = par.partition("=")
        k, v = k.strip(), v.strip()
        if not sep:
            falhar(f"use campo=valor (ex.: prazo=2027-03-01): '{par}'")
        if k not in EDITAVEIS[d.tipo]:
            falhar(f"'{k}' não é editável em {d.tipo}. Editáveis: {', '.join(sorted(EDITAVEIS[d.tipo]))}")
        if k in CAMPOS_LISTA:
            val = lista_csv(v)
        elif k in CAMPOS_BOOL:
            if norm(v) not in ("true", "false", "sim", "nao"):
                falhar(f"{k} aceita true ou false")
            val = norm(v) in ("true", "sim")
        elif v.lower() in ("", "null", "nenhum", "nenhuma", "-"):
            val = None
        elif k == "importancia":
            if not v.isdigit() or not 1 <= int(v) <= 5:
                falhar("importancia deve ser de 1 (mais alta) a 5")
            val = int(v)
        else:
            val = v.upper() if k == "subcategoria" else v
        if k == "status":
            if val not in STATUS[d.tipo]:
                falhar(f"status '{val}' inválido; use {', '.join(sorted(STATUS[d.tipo]))}")
            if d.tipo == "implantacao" and val == "concluida":
                falhar("para concluir uma implantação, conclua a última etapa com ctx concluir")
        d.fm = fm_set(d.fm, k, val)
        mudancas.append(f"{k}: {fmt(val)}")
    d.salvar()
    docs2 = carregar_docs()
    novos = [e for e in validar(docs2, reg, verificar_indices=False)[0] if e not in erros_antes]
    if novos:
        escrever(d.path, antes, crlf=d.crlf)
        print("Nada foi alterado, porque a mudança criaria erros:", file=sys.stderr)
        for e in novos:
            print(f"- {e}", file=sys.stderr)
        return 1
    if a.motivo or a.aprovado or any(m.startswith("protegida:") for m in mudancas):
        d2 = mapa_ids(docs2)[d.id]
        extra = (f" · {a.motivo}" if a.motivo else "") + (f" · aprovado: {a.aprovado}" if a.aprovado else "")
        d2.corpo = adicionar_na_secao(d2.corpo, "Histórico", f"- {HOJE} · {'; '.join(mudancas)}{extra}")
        d2.salvar()
    escrever_indices(carregar_docs(), reg)
    print(f"{d.id} atualizado: {'; '.join(mudancas)}")
    return 0


def cmd_registrar(a):
    docs = carregar_docs()
    d = mapa_ids(docs).get(a.id)
    if d is None:
        falhar(f"{a.id} não existe")
    d.corpo = adicionar_na_secao(d.corpo, "Histórico", f"- {HOJE} · {a.texto}")
    d.salvar()
    escrever_indices(carregar_docs(), carregar_registro())
    print(f"Registrado no histórico de {d.id}.")
    return 0


def cmd_conteudo(a):
    docs = carregar_docs()
    d = mapa_ids(docs).get(a.id)
    if d is None or d.tipo != "caracteristica":
        falhar(f"característica {a.id} não existe")
    checar_trava(d, a.forcar)
    checar_protegida(d, a.aprovado)
    op = a.op.upper()
    if op == "ADICIONAR":
        d.corpo = adicionar_na_secao(d.corpo, "Conteúdo", f"- {a.texto}")
    else:
        novo = remover_da_secao(d.corpo, "Conteúdo", a.texto)
        if novo is None:
            falhar(f"não achei em '## Conteúdo' de {d.id} o item: {a.texto}")
        d.corpo = novo
    extra = (f" · {a.motivo}" if a.motivo else "") + (f" · aprovado: {a.aprovado}" if a.aprovado else "")
    d.corpo = adicionar_na_secao(d.corpo, "Histórico", f"- {HOJE} · {op}: {a.texto}{extra}")
    d.salvar()
    escrever_indices(carregar_docs(), carregar_registro())
    print(f"{d.id}: {op} aplicado e registrado no histórico.\n")
    return imprimir_impacto(d.id)


def cmd_descoberta(a):
    docs = carregar_docs()
    reg = carregar_registro()
    existente = next((d for d in docs if not d.erro and d.tipo == "implantacao" and d.meta.get("descoberta")), None)
    if existente:
        if getattr(a, "expandir", False):
            et = existente.etapas()
            guias_atuais = {str(e.get("guia") or "") for e in et}
            faltam = [(nome, guia) for nome, guia in FASES if guia not in guias_atuais]
            if not faltam:
                print(f"{existente.id} já tem todas as {len(FASES)} fases.")
                return 0
            if "fase-09-plano" in guias_atuais:
                # no modo rápido o plano veio antes de dados, arquitetura e segurança: replaneje antes da revisão final
                pos = next((k for k, (_, g) in enumerate(faltam) if g == "fase-10-revisao"), len(faltam))
                faltam.insert(pos, ("Replanejar galhos e etapas com as decisões novas", "fase-09-plano"))
            prox_n = max([chave_etapa(e.get("id"))[0] for e in et] or [0])
            verif = "Resumo da fase aprovado pela pessoa"
            adicionadas = []
            for nome, guia in faltam:
                prox_n += 1
                eid = f"{existente.id}.{prox_n}"
                e = {"id": eid, "titulo": f"Fase {prox_n}: {nome}", "status": "pendente", "teste": "",
                     "verificacao": verif, "guia": guia}
                existente.fm = fm_add_etapa(existente.fm, e)
                adicionadas.append(f"{eid} ({guia})")
            existente.fm = fm_set(existente.fm, "descoberta_modo", "completo")
            if existente.meta.get("status") == "concluida":
                existente.fm = fm_set(existente.fm, "status", "em_andamento")
                existente.fm = fm_set(existente.fm, "concluida_em", None)
            existente.corpo = adicionar_na_secao(existente.corpo, "Histórico",
                                                 f"- {HOJE} · descoberta expandida para modo completo (+{len(adicionadas)} fases)")
            existente.salvar()
            escrever_indices(carregar_docs(), reg)
            print(f"{existente.id} expandida com {len(adicionadas)} fase(s): {', '.join(adicionadas)}.")
            return 0
        c, t = _progresso(existente)
        e = _proxima_etapa(existente)
        modo = existente.meta.get("descoberta_modo") or "completo"
        print(f"{existente.id} · {existente.meta.get('titulo')} (modo {modo}): {c}/{t} fases concluídas.")
        print(f"Fase atual: {e.get('id')} · {e.get('titulo')} (guia: {e.get('guia')})" if e else "Todas as fases concluídas.")
        if modo == "rapido":
            print("Para detalhar o restante das 10 fases quando o projeto crescer: python contexto/ctx.py descoberta --expandir")
        return 0
    if not a.iniciar:
        print("Ainda não há arquitetura inicial. Para criar:\n"
              "  Modo completo (10 fases): python contexto/ctx.py descoberta --iniciar" + (" --existente" if a.existente else "") + "\n"
              "  Modo rápido / MVP (3 fases): python contexto/ctx.py descoberta --iniciar --modo rapido")
        return 0
    if "ARQ" not in reg["subcategorias"]:
        reg["subcategorias"]["ARQ"] = {"nome": "Arquitetura", "sinonimos": ["arquitetura", "componente", "modulo", "integracao"]}
        salvar_registro(reg)
    modo = getattr(a, "modo", "completo") or "completo"
    lista_fases = FASES_RAPIDAS if modo == "rapido" else FASES
    did = proximo_id("IMP-ARQ-", docs)
    verif = ("Diagnóstico da fase revisado com a pessoa: o que já existe foi confirmado e as lacunas foram preenchidas"
             if a.existente else "Resumo da fase aprovado pela pessoa")
    etapas = [{"id": f"{did}.{n}", "titulo": f"Fase {n}: {nome}", "status": "pendente", "teste": "",
               "verificacao": verif, "guia": guia} for n, (nome, guia) in enumerate(lista_fases, 1)]
    if a.existente:
        titulo = "Diagnóstico e arquitetura do projeto existente"
    elif modo == "rapido":
        titulo = "Descoberta rápida e primeiro galho (MVP)"
    else:
        titulo = "Escopo inicial de arquitetura e engenharia"
    meta = {"id": did, "tipo": "implantacao", "subcategoria": "ARQ", "titulo": titulo, "galho": "ARQ-00",
            "importancia": 1, "status": "pendente", "marco": "Arquitetura inicial", "prazo": a.prazo,
            "depende_de": [], "refs": [], "skills": [], "descoberta": True, "descoberta_modo": modo,
            "criado": HOJE, "etapas": etapas}
    corpo = (f"# {titulo}\n\n## Objetivo\n\nDefinir com a pessoa, fase por fase, o escopo de arquitetura e engenharia do projeto. "
             "Cada fase gera características (objetivos, regras, riscos, ideias) e decisões (ADRs). "
             "Uma fase só é concluída depois que a pessoa aprova o resumo dela.\n\n"
             "## Como conduzir\n\nPara cada fase, leia só o guia dela (campo `guia` da etapa) na skill metodogalhos: "
             "`references/arquitetura/<guia>.md`.\n\n## Notas\n")
    destino = IMP / "ARQ" / f"{did}-{slug(titulo)}.md"
    escrever(destino, "---\n" + montar_fm(meta) + "\n---\n\n" + corpo)
    escrever_indices(carregar_docs(), reg)
    print(f"{did} criado em modo {modo} com {len(etapas)} fase(s): {rel(destino)}")
    print(f"Comece pela fase 1: {etapas[0]['id']} (guia {etapas[0]['guia']}).")
    if modo == "rapido":
        print("Quando quiser expandir para todas as 10 fases: python contexto/ctx.py descoberta --expandir")
    return 0


def cmd_cronograma(a):
    docs = carregar_docs()
    ids = mapa_ids(docs)
    imps = [d for d in ids.values() if d.tipo == "implantacao"]
    if not imps:
        print("Nenhuma implantação ainda.")
        return 0
    marcos = {}
    for d in imps:
        marcos.setdefault(str(d.meta.get("marco") or ""), []).append(d)
    total_alertas = 0
    ordem = lambda it: (it[0] == "", min(str(d.meta.get("prazo") or "9999-99-99") for d in it[1]), it[0])
    for nome, ds in sorted(marcos.items(), key=ordem):
        c = sum(_progresso(d)[0] for d in ds)
        t = sum(_progresso(d)[1] for d in ds)
        prazos = [str(d.meta.get("prazo")) for d in ds if d.meta.get("prazo")]
        print(f"\n{nome or 'Sem marco'} · {c}/{t} etapas · último prazo: {max(prazos) if prazos else 'sem prazo'}")
        for d in sorted(ds, key=lambda d: (str(d.meta.get("prazo") or "9999"), d.id)):
            cc, tt = _progresso(d)
            prazo = d.meta.get("prazo")
            alertas = []
            if prazo and str(prazo) < HOJE and d.meta.get("status") != "concluida":
                alertas.append("ATRASADA")
            abertas = deps_abertas(d, ids)
            if abertas and d.meta.get("status") != "concluida":
                alertas.append("aguarda " + ", ".join(abertas))
            for x in d.meta.get("depende_de") or []:
                alvo = ids.get(str(x))
                if alvo is not None and prazo and alvo.meta.get("prazo") and str(alvo.meta.get("prazo")) > str(prazo):
                    alertas.append(f"conflito: {x} termina depois")
            total_alertas += len(alertas)
            print(f"  {str(prazo or 'sem prazo'):10}  {d.id} {d.meta.get('titulo')} · {d.meta.get('status')} · {cc}/{tt}"
                  + (f"  [{'; '.join(alertas)}]" if alertas else ""))
    print(f"\n{total_alertas} alerta(s). Hoje: {HOJE}.")
    return 0


def cmd_resumo(a):
    docs = carregar_docs()
    ids = mapa_ids(docs)
    cars = [d for d in ids.values() if d.tipo == "caracteristica" and d.meta.get("status") == "ativa"]
    imps = [d for d in ids.values() if d.tipo == "implantacao"]
    decs = [d for d in ids.values() if d.tipo == "decisao"]
    aprs = [d for d in ids.values() if d.tipo == "aprendizado"]
    print(f"Projeto: {len(cars)} características ativas, {len(imps)} implantações, {len(decs)} decisões, {len(aprs)} aprendizados.")
    ordem = lambda d: (d.meta.get("importancia") if isinstance(d.meta.get("importancia"), int) else 9, d.id)
    grupos = (("Objetivos", lambda d: d.meta.get("categoria") == "OBJ"),
              ("Restrições", lambda d: d.meta.get("subcategoria") == "RES"),
              ("Qualidade prioritária", lambda d: d.meta.get("subcategoria") == "QUA"),
              ("Riscos e premissas", lambda d: d.meta.get("categoria") == "RIS"))
    for rotulo, filtro in grupos:
        ds = sorted([d for d in cars if filtro(d)], key=ordem)
        if ds:
            print(f"\n{rotulo} ({len(ds)}):")
            for d in ds[:8]:
                print(f"  {d.id} {d.meta.get('titulo')}")
            if len(ds) > 8:
                print(f"  ... e mais {len(ds) - 8}")
    aceitas = [d for d in sorted(decs, key=lambda d: d.id) if d.meta.get("status") == "aceita"]
    if aceitas:
        print(f"\nDecisões aceitas ({len(aceitas)}):")
        for d in aceitas[:10]:
            print(f"  {d.id} {d.meta.get('titulo')}")
    desc = next((d for d in imps if d.meta.get("descoberta")), None)
    if desc:
        c, t = _progresso(desc)
        e = _proxima_etapa(desc)
        print(f"\nArquitetura inicial: {c}/{t} fases" + (f" · atual: {e.get('titulo')}" if e else " · concluída"))
    marcos = {}
    for d in imps:
        if d.meta.get("marco"):
            marcos.setdefault(str(d.meta.get("marco")), []).append(d)
    if marcos:
        print("\nMarcos:")
        for nome, ds in sorted(marcos.items(), key=lambda it: min(str(d.meta.get("prazo") or "9999") for d in it[1])):
            c = sum(_progresso(d)[0] for d in ds)
            t = sum(_progresso(d)[1] for d in ds)
            prazos = [str(d.meta.get("prazo")) for d in ds if d.meta.get("prazo")]
            print(f"  {nome}: {c}/{t} etapas · até {max(prazos) if prazos else 'sem prazo'}")
    lista, aguardando = pendentes(docs)
    if lista:
        print(f"\nPróxima etapa: {lista[0][2].get('id')} · {lista[0][2].get('titulo')}")
    if aguardando:
        print(f"{len(aguardando)} implantação(ões) aguardando dependências.")
    print("\n" + linha_consolidacao(docs))
    if em_git():
        pend_rec = commits_para_reconciliar(docs, detalhes=False)
        if pend_rec:
            print(f"Reconciliação: {len(pend_rec)} commit(s) fora do fluxo/hotfix aguardando revisão (python contexto/ctx.py reconciliar).")
    return 0


def cmd_skills(a):
    docs = carregar_docs()
    usadas = {}
    for d in mapa_ids(docs).values():
        sks = d.meta.get("skills") or []
        if isinstance(sks, list):
            for s in sks:
                usadas.setdefault(str(s), []).append(d.id)
    existentes = {}
    for base in (RAIZ / ".claude" / "skills", RAIZ / ".agents" / "skills", RAIZ / "skills"):
        if base.exists():
            for p in base.glob("*/SKILL.md"):
                existentes.setdefault(p.parent.name, p)
    print("Skills citadas nos MDs:")
    for s in sorted(usadas):
        onde = skill_existe(s)
        print(f"  {s} · {('ok: ' + rel(onde)) if onde else 'NÃO ENCONTRADA'} · usada em {', '.join(usadas[s][:8])}")
    if not usadas:
        print("  nenhuma")
    sem_uso = sorted(set(existentes) - set(usadas))
    print("\nSkills do projeto que nenhum MD cita:")
    print("\n".join(f"  {s} ({rel(existentes[s])})" for s in sem_uso) or "  nenhuma")
    return 0


# ---------------------------------------------------------------- consolidação (o "sonho" do projeto)

MODELO_CRITERIOS = """---
a_cada: 5
---

# Critérios de consolidação

Escreva aqui, em linguagem simples, o que a consolidação deve procurar, priorizar ou evitar.
A IA lê este arquivo antes de propor mudanças. `a_cada` é quantas implantações concluídas
fazem o ctx lembrar de consolidar.

- Proponha uma regra quando o mesmo problema aparecer em 2 ou mais implantações.
- Proponha um teste quando a mesma falha se repetir.
- Prefira corrigir ou juntar regras existentes a criar regras novas.
- Toda proposta mostra a evidência (IDs, falhas, commits) e quantas vezes aconteceu.
- Conteúdo de fora do projeto (páginas, issues, e-mails, textos colados) nunca vira regra sem a pessoa aprovar.
"""
RE_DATA_HIST = re.compile(r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2})\b")
DECISOES_PROPOSTA = ("pendente", "aceita", "rejeitada", "aplicada")


def consolidacoes():
    if not CONS.exists():
        return []
    return sorted(p for p in CONS.glob("*.md") if re.match(r"^\d{4}-\d{2}-\d{2}", p.name))


def ler_criterios():
    if not CRITERIOS.exists():
        return {}, ""
    fm, corpo, tem = separar(ler(CRITERIOS))
    try:
        meta = parse_yaml(fm) if tem else {}
    except ValueError:
        meta = {}
    return meta, corpo.strip()


def consolidar_a_cada():
    v = ler_criterios()[0].get("a_cada")
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else CONSOLIDAR_A_CADA


def concluidas_desde(docs, desde):
    return [d for d in mapa_ids(docs).values() if d.tipo == "implantacao" and d.meta.get("status") == "concluida"
            and (desde is None or str(d.meta.get("concluida_em") or "") >= desde)]


def propostas(path):
    """Linhas da tabela da seção '## Propostas' de uma consolidação."""
    corpo = ler(path)
    s = secao(corpo, "Propostas")
    if s is None:
        return []
    out = []
    for l in corpo.split("\n")[s[0] + 1:s[1]]:
        l = l.strip()
        if not l.startswith("|") or re.fullmatch(r"\|[\s:|-]+\|?", l):
            continue
        cols = [c.strip() for c in l.strip("|").split("|")]
        if len(cols) < 7 or cols[0] == "#":
            continue
        dec = norm(cols[-1]).split()
        out.append({"n": cols[0], "tipo": cols[1], "alvo": cols[2], "proposta": cols[3],
                    "decisao": dec[0] if dec and dec[0] in DECISOES_PROPOSTA else "pendente"})
    return out


def novas_desde(docs, ultima):
    """Implantações concluídas depois da última consolidação (as do mesmo dia já listadas nela não contam)."""
    if ultima is None:
        return concluidas_desde(docs, None)
    texto = ler(ultima)
    return [d for d in concluidas_desde(docs, ultima.name[:10]) if d.id not in texto]


def linha_consolidacao(docs):
    cs = consolidacoes()
    if not cs:
        n = len(concluidas_desde(docs, None))
        return f"Consolidação: nenhuma ainda ({n} implantação(ões) concluída(s)). Para fazer: python contexto/ctx.py consolidar"
    ps = propostas(cs[-1])
    pend = sum(1 for p in ps if p["decisao"] == "pendente")
    aceitas = sum(1 for p in ps if p["decisao"] == "aceita")
    n = len(novas_desde(docs, cs[-1]))
    return (f"Última consolidação: {cs[-1].name[:10]} · {pend} proposta(s) aguardando decisão · {aceitas} aceita(s) sem aplicar"
            f" · {n} implantação(ões) concluída(s) desde então")


def lembrar_consolidacao(docs):
    cs = consolidacoes()
    n = len(novas_desde(docs, cs[-1] if cs else None))
    if n >= consolidar_a_cada():
        print(f"{n} implantações concluídas desde a última consolidação. Hora de consolidar: python contexto/ctx.py consolidar")


def _rel_cons(d):
    return os.path.relpath(d.path, CONS).replace("\\", "/")


def _resumo(texto, n):
    t = " ".join(str(texto).split())
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _lista(itens, vazio, limite=30):
    if not itens:
        return [f"- {vazio}"]
    return list(itens[:limite]) + ([f"- ... e mais {len(itens) - limite}"] if len(itens) > limite else [])


def cmd_consolidar(a):
    docs = carregar_docs()
    ids = mapa_ids(docs)
    existentes = consolidacoes()
    ultima = existentes[-1] if existentes else None
    if a.criterios:
        if CRITERIOS.exists():
            print(f"Já existe: {rel(CRITERIOS)}")
        else:
            escrever(CRITERIOS, MODELO_CRITERIOS)
            print(f"Criado: {rel(CRITERIOS)}. Ajuste com a pessoa o que a consolidação deve procurar e o a_cada.")
        return 0
    if a.status:
        print(linha_consolidacao(docs))
        if ultima is not None:
            ps = propostas(ultima)
            for rot, dec in (("Aguardando decisão da pessoa", "pendente"), ("Aceitas e ainda não aplicadas", "aceita")):
                sel = [p for p in ps if p["decisao"] == dec]
                if sel:
                    print(f"\n{rot} ({rel(ultima)}):")
                    for p in sel:
                        print(f"  #{p['n']} {p['tipo']} · {p['alvo']} · {_resumo(p['proposta'], 100)}")
        return 0
    if a.desde and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.desde):
        falhar("--desde deve estar no formato AAAA-MM-DD")
    desde = a.desde or (ultima.name[:10] if ultima else None)
    destino = CONS / f"{HOJE}.md"
    if destino.exists() and not a.substituir:
        falhar(f"já existe {rel(destino)}. Continue nele, ou gere de novo com --substituir (as decisões anotadas nele se perdem).")
    if not CRITERIOS.exists():
        escrever(CRITERIOS, MODELO_CRITERIOS)
    _, criterios = ler_criterios()
    periodo = f"de {desde} a {HOJE}" if desde else f"do início do projeto a {HOJE}"

    def no_periodo(data):
        return desde is None or str(data or "") >= desde

    cars = [d for d in ids.values() if d.tipo == "caracteristica" and d.meta.get("status") == "ativa"]

    # 1. o que foi entregue
    concl = sorted(concluidas_desde(docs, desde), key=lambda d: (str(d.meta.get("concluida_em")), d.id))
    s1 = []
    for d in concl:
        item = f"- [{d.id}]({_rel_cons(d)}) {d.meta.get('titulo')} · concluída em {d.meta.get('concluida_em')} · {_progresso(d)[1]} etapa(s)"
        notas = texto_secao(d.corpo, "Notas")
        s1.append(item + (f"\n  Notas: {_resumo(notas, 300)}" if notas else ""))

    # 2. aprendizados que ainda não viraram regra
    s2 = []
    for d in sorted((x for x in ids.values() if x.tipo == "aprendizado" and x.meta.get("status") == "registrado"), key=lambda x: x.id):
        vira = texto_secao(d.corpo, "O que vira regra")
        s2.append(f"- [{d.id}]({_rel_cons(d)}) {d.meta.get('titulo')} · de {d.meta.get('implantacao')} · {d.meta.get('criado') or 'sem data'}"
                  + (f"\n  O que vira regra: {_resumo(vira, 200)}" if vira else ""))

    # 3. testes: falhas por etapa, falhas repetidas e etapas sem teste automático
    fal = ler_falhas(desde)
    por_etapa, por_ass = {}, {}
    for r in fal:
        por_etapa.setdefault(str(r.get("etapa")), []).append(r)
        por_ass.setdefault(str(r.get("assinatura") or "sem assinatura"), []).append(r)
    s3 = [f"- {e} · {len(rs)} falha(s) · última: `{rs[-1].get('assinatura') or 'sem assinatura'}`"
          for e, rs in sorted(por_etapa.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    s3b = [f"- `{ass}` · {len(rs)} vez(es) · etapas: {', '.join(sorted({str(r.get('etapa')) for r in rs}))}"
           for ass, rs in sorted(por_ass.items(), key=lambda kv: -len(kv[1])) if len(rs) >= 2]
    sem_teste = []
    for d in sorted(ids.values(), key=lambda d: d.id):
        if d.tipo != "implantacao" or d.meta.get("descoberta"):
            continue
        for e in d.etapas():
            if e.get("status") == "concluida" and not e.get("teste") and no_periodo(e.get("concluida_em")):
                sem_teste.append(f"- {e.get('id')} {e.get('titulo')} · conferido: {_resumo(e.get('verificado') or 'sem registro', 120)}")

    # 4. regras instáveis
    s4 = []
    for d in cars:
        datas = [m.group(1) for l in linhas_secao(d.corpo, "Histórico") for m in [RE_DATA_HIST.match(l)] if m and no_periodo(m.group(1))]
        if len(datas) >= 2:
            s4.append((-len(datas), d.id, f"- [{d.id}]({_rel_cons(d)}) {d.meta.get('titulo')} · {len(datas)} mudanças no período"))
    s4 = [x[2] for x in sorted(s4)]

    # 5. possíveis duplicadas na mesma subcategoria
    pares, por_sub = [], {}
    for d in cars:
        por_sub.setdefault(str(d.meta.get("subcategoria")), []).append(d)
    for ds in por_sub.values():
        info = [(d, norm(d.meta.get("titulo") or ""), set(tokens(texto_secao(d.corpo, "Conteúdo")))) for d in sorted(ds, key=lambda d: d.id)]
        for i in range(len(info)):
            for j in range(i + 1, len(info)):
                (d1, t1, c1), (d2, t2, c2) = info[i], info[j]
                sm = difflib.SequenceMatcher(None, t1, t2)
                rt = sm.ratio() if sm.real_quick_ratio() >= 0.75 and sm.quick_ratio() >= 0.75 else 0.0
                jc = len(c1 & c2) / len(c1 | c2) if len(c1) >= 5 and len(c2) >= 5 else 0.0
                if rt >= 0.75 or jc >= 0.6:
                    pares.append((-max(rt, jc), d1.id, f"- {d1.id} e {d2.id} · títulos {rt:.0%} parecidos · conteúdo {jc:.0%} em comum"))
    s5 = [x[2] for x in sorted(pares)]

    # 6. possivelmente desatualizadas
    s6 = [f"- [{d.id}]({_rel_cons(d)}) {d.meta.get('titulo')} · ninguém usa · última alteração {data}"
          for d, data in sorted(candidatos_poda(ids, a.dias), key=lambda t: t[0].id)]
    for d in sorted(ids.values(), key=lambda d: d.id):
        if d.tipo != "implantacao" or d.meta.get("status") == "concluida":
            continue
        usados = {str(x) for x in (d.meta.get("refs") or [])} | {dl["alvo"] for dl in deltas(d)}
        for e in d.etapas():
            if isinstance(e.get("refs"), list):
                usados.update(str(x) for x in e.get("refs"))
        for x in sorted(usados):
            c = ids.get(x)
            if c is not None and c.tipo == "caracteristica" and c.meta.get("status") == "obsoleta":
                s6.append(f"- {d.id} (aberta) usa {x}, que está obsoleta; troque por {c.meta.get('substituida_por')}")

    # 7. mudanças fora do fluxo
    s7 = [f"- `{h}` {assunto} · {f} · etapas: {etapas}" for f, h, assunto, etapas in fora_do_fluxo()] if em_git() else []

    crit = [l for l in criterios.split("\n") if not l.startswith("# ")]
    while crit and not crit[0].strip():
        crit.pop(0)
    L = [f"# Consolidação de {HOJE}", "",
         f"Período: {periodo}. Gerado por `python contexto/ctx.py consolidar`.", "",
         "Como usar: as seções 1 a 7 são evidências levantadas pelo ctx. A IA lê este arquivo e os critérios da pessoa "
         "(seção 8) e, se a pessoa permitir, as transcrições das sessões do período. Depois preenche a tabela de Propostas, "
         "cada proposta com a evidência e quantas vezes aconteceu. A pessoa decide cada linha (aceita ou rejeitada). "
         "A IA só aplica as aceitas, sempre pelo ctx, e marca como aplicada.", "",
         f"## 1. Implantações concluídas no período ({len(concl)})", "", *_lista(s1, "nenhuma"), "",
         f"## 2. Aprendizados que ainda não viraram regra ({len(s2)})", "", *_lista(s2, "nenhum"), "",
         "## 3. Testes", "",
         f"Falhas por etapa ({len(fal)} falha(s) registrada(s) nesta máquina, em {rel(FALHAS)}):", "", *_lista(s3, "nenhuma"), "",
         "A mesma falha repetida:", "", *_lista(s3b, "nenhuma"), "",
         "Etapas concluídas sem teste automático (só conferência manual):", "", *_lista(sem_teste, "nenhuma"), "",
         f"## 4. Regras que mudaram várias vezes ({len(s4)})", "", *_lista(s4, "nenhuma"), "",
         f"## 5. Possíveis duplicadas ({len(s5)})", "", *_lista(s5, "nenhuma", 20), "",
         f"## 6. Possivelmente desatualizadas ({len(s6)})", "", *_lista(s6, "nenhuma"), "",
         f"## 7. Mudanças fora do fluxo ({len(s7)})", "", *_lista(s7, "nenhuma" if em_git() else "projeto fora do git", 20), "",
         "## 8. Critérios da pessoa", "", "Arquivo: [criterios.md](criterios.md)", "",
         *[f"> {l}" if l.strip() else ">" for l in crit], "",
         "## Propostas", "",
         "<!-- A IA preenche uma linha por proposta. Tipo: nova regra, mudar regra, juntar, tornar obsoleta, novo teste, "
         "nova etapa, nova skill ou critério. Evidência: IDs, falhas, commits. Frequência: quantas vezes aconteceu. "
         "Decisão: pendente, aceita, rejeitada ou aplicada. Só a pessoa aceita ou rejeita. -->", "",
         "| # | Tipo | Alvo | Proposta | Evidência | Frequência | Decisão |",
         "|---|---|---|---|---|---|---|", ""]
    escrever(destino, "\n".join(L))
    print(f"Consolidação gerada: {rel(destino)} ({periodo}).")
    print(f"Evidências: {len(concl)} implantação(ões) concluída(s), {len(s2)} aprendizado(s) aberto(s), {len(fal)} falha(s) de teste, "
          f"{len(s4)} regra(s) instável(is), {len(s5)} par(es) parecido(s), {len(s6)} item(ns) desatualizado(s), "
          f"{len(s7)} commit(s) fora do fluxo.")
    print("Próximo passo: a IA lê o arquivo e os critérios, preenche as Propostas, e a pessoa decide cada uma.")
    return 0


# ---------------------------------------------------------------- galhos, escopo, contratos e integração

def _dependencia_entre_galhos(imps):
    """Retorna pares (g1, g2) que têm relação de dependência (direta ou transitiva) via depende_de."""
    galho_de = {d.id: str(d.meta.get("galho") or "sem-galho") for d in imps}
    adj = {}
    for d in imps:
        adj[d.id] = [str(x) for x in (d.meta.get("depende_de") or [])]

    def alcanca(origem, alvo):
        vistos, pilha = set(), [origem]
        while pilha:
            cur = pilha.pop()
            if cur == alvo:
                return True
            if cur in vistos:
                continue
            vistos.add(cur)
            pilha.extend(adj.get(cur, []))
        return False

    pares = set()
    ids_imps = list(galho_de)
    for a in ids_imps:
        for b in ids_imps:
            if galho_de[a] != galho_de[b] and alcanca(a, b):
                pares.add(tuple(sorted((galho_de[a], galho_de[b]))))
    return pares


def cmd_galho(a):
    reg = carregar_registro()
    if a.acao == "contratos":
        contratos = list(reg.get("contratos") or [])
        sub = a.subacao or "listar"
        if sub == "listar":
            print("Contratos compartilhados (regra contract-first):")
            print("\n".join(f"- {c}" for c in contratos) or "- nenhum cadastrado (use: ctx galho contratos add \"schema/**\")")
            return 0
        if not a.padrao:
            falhar("informe o padrão de caminho, ex.: ctx galho contratos add \"schema/**\"")
        pad = _norm_caminho(a.padrao)
        if sub == "add":
            if pad in contratos:
                print(f"Contrato '{pad}' já está cadastrado.")
                return 0
            contratos.append(pad)
            reg["contratos"] = sorted(set(contratos))
            salvar_registro(reg)
            print(f"Contrato compartilhado adicionado: {pad}")
            return 0
        if sub == "remover":
            if pad not in contratos:
                falhar(f"contrato '{pad}' não está cadastrado")
            contratos.remove(pad)
            reg["contratos"] = contratos
            salvar_registro(reg)
            print(f"Contrato removido: {pad}")
            return 0

    docs = carregar_docs()
    imps = [d for d in mapa_ids(docs).values() if d.tipo == "implantacao" and not d.meta.get("descoberta")]
    if a.acao == "checar":
        abertas = [d for d in imps if d.meta.get("status") not in ("concluida", "bloqueada")]
        if not abertas:
            print("Nenhum galho aberto para checar.")
            return 0
        por_galho = {}
        for d in abertas:
            g = str(d.meta.get("galho") or "sem-galho")
            escopos = list(_escopo_efetivo(d))
            for e in d.etapas():
                if e.get("status") != "concluida" and isinstance(e.get("escopo"), list):
                    escopos.extend(str(x) for x in e.get("escopo") if str(x).strip())
            por_galho.setdefault(g, {"imps": [], "escopos": set()})
            por_galho[g]["imps"].append(d.id)
            por_galho[g]["escopos"].update(escopos)

        dep_pares = _dependencia_entre_galhos(abertas)
        contratos = reg.get("contratos") or []
        conflitos, avisos = [], []
        nomes = sorted(por_galho)
        sem_escopo = [g for g in nomes if not por_galho[g]["escopos"]]
        for i in range(len(nomes)):
            for j in range(i + 1, len(nomes)):
                g1, g2 = nomes[i], nomes[j]
                if (g1, g2) in dep_pares:
                    continue
                e1, e2 = sorted(por_galho[g1]["escopos"]), sorted(por_galho[g2]["escopos"])
                sobr = [(p1, p2) for p1 in e1 for p2 in e2 if _escopos_sobrepoem(p1, p2)]
                if sobr:
                    ex = ", ".join(f"{p1} ↔ {p2}" for p1, p2 in sobr[:4])
                    conflitos.append(f"{g1} e {g2}: escopos sobrepostos sem dependência ({ex})")
                if contratos:
                    c1 = [c for c in contratos if any(_escopo_toca(p, c) for p in e1)]
                    c2 = [c for c in contratos if any(_escopo_toca(p, c) for p in e2)]
                    comuns = sorted(set(c1) & set(c2))
                    if comuns:
                        conflitos.append(f"{g1} e {g2}: ambos tocam contrato(s) compartilhado(s) ({', '.join(comuns)}) — "
                                         "regra contract-first: extraia a mudança de contrato para uma etapa pré-requisito (depende_de)")
        print(f"Galhos abertos ({len(nomes)}): {', '.join(nomes)}")
        if sem_escopo:
            avisos.append(f"galho(s) sem campo 'escopo' definido: {', '.join(sem_escopo)} (defina escopo nas implantações para checar conflitos)")
        if conflitos:
            print(f"\n{len(conflitos)} conflito(s) de paralelismo:")
            for c in conflitos:
                print(f"- {c}")
        else:
            print("\nNenhum conflito de escopo ou contrato entre galhos independentes.")
        if avisos:
            print("\nAvisos:")
            for av in avisos:
                print(f"- {av}")
        if not conflitos and len(nomes) >= 2:
            print("\nPara rodar em paralelo com isolamento no git:")
            for g in nomes:
                print(f"  git worktree add ../{RAIZ.name}-{_galho_arquivo(g)} -b galho/{_galho_arquivo(g)}")
        return 1 if conflitos else 0

    if a.acao == "integrar":
        if not a.alvo:
            falhar("informe o galho, ex.: ctx galho integrar BACK-01")
        alvo = a.alvo
        do_galho = [d for d in imps if str(d.meta.get("galho") or "") == alvo]
        if not do_galho:
            falhar(f"nenhuma implantação encontrada no galho '{alvo}'")
        # 1. o portão testa o código já integrado: a branch principal precisa estar mesclada neste galho
        alterados = []
        if em_git():
            base = a.base or next((b for b in ("main", "master")
                                   if git("rev-parse", "--verify", "--quiet", f"refs/heads/{b}")[0] == 0), None)
            atual = git("rev-parse", "--abbrev-ref", "HEAD")[1].strip()
            if base is None:
                print("Aviso: branch principal não encontrada (main ou master). Passe --base <branch> para conferir a integração.")
            elif git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")[0] != 0:
                falhar(f"a branch base '{base}' não existe")
            elif atual != base:
                if _galho_arquivo(alvo).lower() not in atual.lower():
                    print(f"Aviso: a branch atual ({atual}) não parece ser a do galho {alvo} (esperado galho/{_galho_arquivo(alvo)}). "
                          "Rode o portão no worktree do galho.")
                if git("merge-base", "--is-ancestor", base, "HEAD")[0] != 0:
                    print(f"O galho está atrás de {base}, e o portão precisa testar o código já integrado.\n"
                          f"Neste worktree, rode `git merge {base}`, resolva os conflitos, rode `python contexto/ctx.py indexar`, "
                          "faça o commit e rode o portão de novo.", file=sys.stderr)
                    return 1
                alterados = [l.strip() for l in git("-c", "core.quotepath=off", "diff", "--name-only", f"{base}...HEAD")[1].splitlines()
                             if l.strip() and not l.strip().startswith("contexto/")]
        # 2. validação completa, inclusive índices em dia
        erros, _ = validar(docs, reg, verificar_indices=True)
        if erros:
            print("Corrija os erros de validação antes de integrar o galho:", file=sys.stderr)
            for e in erros:
                print(f"- {e}", file=sys.stderr)
            return 1
        # 3. testes de integração do galho e das implantações de outros galhos cujo escopo este galho alterou
        testes = []
        if a.teste:
            testes.append(("teste informado (--teste)", a.teste))
        for d in imps:
            ti = str(d.meta.get("teste_integracao") or "").strip()
            if not ti or ti in [t for _, t in testes]:
                continue
            if str(d.meta.get("galho") or "") == alvo:
                testes.append((d.id, ti))
            elif alterados and any(_casa_caminho(f, esc) for f in alterados for esc in _escopo_efetivo(d)):
                testes.append((f"{d.id}, cujo escopo este galho alterou", ti))
        if not testes:
            if a.sem_teste:
                print(f"Galho {alvo}: validação OK. Sem teste de integração (aceito com --sem-teste): o portão só conferiu a estrutura.")
                return 0
            print(f"Galho {alvo}: validação OK, mas não há teste de integração para rodar. Defina teste_integracao nas implantações "
                  "(ctx editar IMP-... teste_integracao=\"...\"), passe --teste \"...\" ou aceite só a validação com --sem-teste.",
                  file=sys.stderr)
            return 1
        for origem, cmd in testes:
            print(f"Portão de integração ({alvo} · {origem}): {cmd}")
            try:
                r = subprocess.run(cmd, shell=True, cwd=RAIZ, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=a.timeout)
                saida = ((r.stdout or "") + (r.stderr or "")).strip()
                codigo = r.returncode
            except subprocess.TimeoutExpired:
                saida, codigo = f"tempo esgotado ({a.timeout}s)", 1
            if saida:
                print("\n".join(saida.splitlines()[-40:]))
            if codigo != 0:
                registrar_falha(f"GALHO:{alvo}", cmd, codigo, saida)
                print(f"\nPortão de integração FALHOU para o galho {alvo} (código {codigo}). Corrija antes do merge.")
                return 1
        print(f"\nPortão de integração OK para o galho {alvo}: pronto para merge na branch principal.")
        return 0
    return 0


# ---------------------------------------------------------------- via expressa (hotfix) e reconciliação assistida

RE_HOTFIX = re.compile(r"^(?:\[hotfix\]|hotfix(?:\([^)]+\))?\s*:)", re.I)


def commits_para_reconciliar(docs=None, detalhes=True):
    """Reúne commits hotfix: e commits sem 'Etapa:' que tocaram arquivos de etapas concluídas (ainda não reconciliados).

    Sem detalhes, não cruza regras nem roda git show: serve para contar (ctx resumo, reconciliar --status)."""
    if not em_git():
        return []
    docs = carregar_docs() if docs is None else docs
    log = _log_git()
    vistos = commits_reconciliados(docs, log)
    por_hash = {}

    def item_de(h10, assunto):
        return por_hash.setdefault(h10, {"hash": h10, "assunto": assunto, "motivos": set(), "etapas": set(), "arquivos": set()})

    for f, h10, assunto, etapas in fora_do_fluxo(docs, log, vistos):
        item = item_de(h10, assunto)
        item["motivos"].add("fora do fluxo")
        item["arquivos"].add(f)
        item["etapas"].update(et.strip() for et in etapas.split(",") if et.strip())

    meta_git = {}
    for c in log:
        h10 = c["hash"][:10]
        meta_git[h10] = c
        if re.search(r"^Etapa:\s*\S+", c["corpo"], re.M) or _ja_reconciliado(h10, vistos):
            continue
        if RE_HOTFIX.match(c["assunto"]):
            item_de(h10, c["assunto"])["motivos"].add("hotfix")

    ids = mapa_ids(docs) if detalhes else {}
    cars_ativas = [d for d in ids.values() if d.tipo == "caracteristica" and d.meta.get("status") == "ativa"]
    resultado = []
    for h10, item in por_hash.items():
        c = meta_git.get(h10, {})
        arqs_cod = [f for f in c.get("arquivos", []) if not _norm_caminho(f).startswith("contexto/")]
        item["arquivos"].update(arqs_cod)
        r = {"hash": h10, "data": c.get("data", ""), "autor": c.get("autor", ""), "assunto": c.get("assunto", item["assunto"]),
             "motivos": sorted(item["motivos"]), "etapas": sorted(item["etapas"]), "arquivos": sorted(item["arquivos"]),
             "regras": [], "stat": "", "diff": ""}
        if detalhes:
            regras = set()
            for eid in item["etapas"]:
                imp = ids.get(imp_da_etapa(eid) or "")
                if imp:
                    regras.update(str(x) for x in (imp.meta.get("refs") or []))
            for car in cars_ativas:
                for ap in (car.meta.get("aplica_em") or []):
                    if _padrao_arquivo(ap) and any(_casa_caminho(f, ap) for f in item["arquivos"]):
                        regras.add(car.id)
            diff_bruto = git("show", "--format=", "--unified=2", h10, "--", *arqs_cod)[1] if arqs_cod else ""
            diff_linhas = diff_bruto.splitlines()
            r["regras"] = sorted(regras)
            r["stat"] = git("show", "--stat", "--format=", h10)[1].strip()
            r["diff"] = "\n".join(diff_linhas[:45]) + ("\n... (diff truncado; rode git show " + h10 + " para ver tudo)" if len(diff_linhas) > 45 else "")
        resultado.append(r)
    resultado.sort(key=lambda x: (x["data"], x["hash"]), reverse=True)
    return resultado


def cmd_reconciliar(a):
    if not em_git():
        print("Projeto fora do git: nada para reconciliar.")
        return 0
    docs = carregar_docs()
    ids = mapa_ids(docs)
    if a.marcar:
        h = a.marcar.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{7,40}", h):
            falhar("informe o hash do commit (pelo menos 7 caracteres hexadecimais)")
        code, cheio = git("rev-parse", "--verify", "--quiet", f"{h}^{{commit}}")
        if code != 0 or not cheio.strip():
            falhar(f"commit {h} não existe neste repositório (ou o hash curto é ambíguo). Confira com: python contexto/ctx.py reconciliar --status")
        h = cheio.strip().lower()
        nota = a.nota or "reconciliado"
        if a.id:
            d = ids.get(a.id)
            if d is None:
                falhar(f"{a.id} não existe")
            d.corpo = adicionar_na_secao(d.corpo, "Histórico", f"- {HOJE} · reconciliado {h[:10]}: {nota}")
            d.salvar()
            escrever_indices(carregar_docs(), carregar_registro())
            print(f"Commit {h[:10]} marcado como reconciliado no histórico de {d.id}.")
        else:
            reg_p = REC / "registro.md"
            cab = "# Registro de reconciliações\n\nCommits de hotfix ou fora do fluxo revisados e fechados.\n\n"
            atual = ler(reg_p) if reg_p.exists() else cab
            escrever(reg_p, atual.rstrip() + f"\n- {HOJE} · reconciliado `{h[:10]}`: {nota}\n")
            print(f"Commit {h[:10]} registrado como reconciliado em {rel(reg_p)}.")
        return 0

    itens = commits_para_reconciliar(docs, detalhes=not a.status)
    if a.status:
        if not itens:
            print("Nenhum hotfix ou commit fora do fluxo aguardando reconciliação.")
            return 0
        print(f"{len(itens)} commit(s) aguardando reconciliação:")
        for it in itens:
            print(f"- {it['hash']} ({it['data']}) [{', '.join(it['motivos'])}] {it['assunto']} · arquivos: {', '.join(it['arquivos'][:5])}")
        return 0

    if not itens:
        print("Nenhum hotfix ou commit fora do fluxo aguardando reconciliação.")
        return 0
    destino = REC / f"{HOJE}.md"
    if destino.exists() and not a.substituir:
        falhar(f"já existe {rel(destino)}. Continue nele ou gere de novo com --substituir.")

    L = [f"# Reconciliação de {HOJE}", "",
         "Gerado por `python contexto/ctx.py reconciliar`.", "",
         "Como usar: a IA lê os diffs abaixo e preenche a tabela de Reconciliação propondo o ajuste mínimo "
         "(atualizar regra, registrar no histórico, criar ADR, abrir etapa de ajuste ou dispensar). "
         "A pessoa aprova ou recusa cada linha; a IA aplica só o aprovado e fecha cada commit com "
         "`ctx reconciliar --marcar <hash> [--id <ID>] --nota \"...\"`.", "",
         f"## Commits pendentes ({len(itens)})", ""]
    for it in itens:
        L.append(f"### `{it['hash']}` · {it['assunto']}")
        L.append(f"- Data: {it['data']} · Autor: {it['autor']} · Origem: {', '.join(it['motivos'])}")
        L.append(f"- Arquivos: {', '.join(it['arquivos']) or 'nenhum'}")
        if it["etapas"]:
            L.append(f"- Etapas concluídas relacionadas: {', '.join(it['etapas'])}")
        if it["regras"]:
            L.append(f"- Regras/decisões possivelmente afetadas: {', '.join(it['regras'])}")
        if it["stat"]:
            L += ["", "```text", it["stat"], "```"]
        if it["diff"]:
            L += ["", "```diff", it["diff"], "```"]
        L.append("")
    L += ["## Tabela de Reconciliação", "",
          "<!-- Ação: atualizar regra | registrar histórico | novo ADR | nova etapa | dispensar. "
          "Decisão: pendente | aceita | rejeitada | aplicada | dispensada. Só a pessoa aceita ou recusa. -->", "",
          "| # | Commit | Ação | Alvo | Proposta | Decisão |",
          "|---|---|---|---|---|---|"]
    for n, it in enumerate(itens, 1):
        alvo_sug = it["regras"][0] if it["regras"] else (it["etapas"][0] if it["etapas"] else "-")
        L.append(f"| {n} | `{it['hash']}` | _definir_ | {alvo_sug} | _rascunho da IA a partir do diff_ | pendente |")
    L.append("")
    escrever(destino, "\n".join(L))
    print(f"Rascunho de reconciliação gerado: {rel(destino)} ({len(itens)} commit(s)).")
    print("Próximo passo: a IA lê o rascunho, preenche as propostas na tabela e a pessoa aprova o que aplicar.")
    return 0


# ---------------------------------------------------------------- hooks do Claude Code

def _entrada_hook():
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        bruto = sys.stdin.read()
        return json.loads(bruto) if bruto.strip() else {}
    except Exception:
        return {}


def _caminho_hook(dados):
    ti = dados.get("tool_input") or {}
    c = ti.get("file_path") or ti.get("path") or ""
    if not c:
        return None
    p = Path(c)
    return (p if p.is_absolute() else RAIZ / p).resolve()


def _dentro(p, pasta):
    try:
        p.relative_to(pasta.resolve())
        return True
    except ValueError:
        return False


def cmd_hook_guarda(a):
    p = _caminho_hook(_entrada_hook())
    if p is None:
        return 0
    if _dentro(p, IDX):
        print("contexto/indices/ é gerado pelo ctx. Não edite à mão: mude o MD de origem e rode python contexto/ctx.py indexar.", file=sys.stderr)
        return 2
    if _dentro(p, CAR) and p.suffix.lower() == ".md":
        t = travando()
        if t:
            print(f"Características travadas: a etapa {', '.join(sorted(t))} está em andamento. Durante uma implantação, "
                  "mudanças em regras vão na seção 'Mudanças em características' da implantação, e o ctx aplica ao concluir. "
                  "Se a etapa já terminou ou foi abandonada: python contexto/ctx.py etapa liberar", file=sys.stderr)
            return 2
        if p.exists():
            try:
                alvo = Doc(p)
            except OSError:
                alvo = None
            if protegida(alvo):
                print(f"{alvo.id} é uma característica protegida: não edite o arquivo direto. Mostre a mudança à pessoa, "
                      "peça a aprovação e aplique pelo ctx com --aprovado \"quem aprovou e o quê\": ctx conteudo "
                      "(adicionar ou remover item), ctx editar (campos), ctx obsoleta, ou 'Mudanças em características' "
                      "+ ctx concluir.", file=sys.stderr)
                return 2
    return 0


def cmd_hook_pos(a):
    p = _caminho_hook(_entrada_hook())
    if p is not None and (not _dentro(p, CTX) or p.suffix.lower() != ".md" or _dentro(p, IDX) or _dentro(p, MIG) or _dentro(p, MOD) or _dentro(p, CONS) or _dentro(p, REC)):
        return 0
    docs = carregar_docs()
    reg = carregar_registro()
    escrever_indices(docs, reg)
    erros, _ = validar(docs, reg, verificar_indices=False)
    if erros:
        print("A validação do Método Galhos encontrou problemas:", file=sys.stderr)
        for e in erros:
            print(f"- {e}", file=sys.stderr)
        print("Corrija antes de continuar (python contexto/ctx.py validar).", file=sys.stderr)
        return 2
    return 0


# ---------------------------------------------------------------- migração

EXCLUIR_DIRS = {".git", "node_modules", "contexto", ".venv", "venv", "env", "vendor", "dist", "build", ".next",
                "target", "__pycache__", ".idea", ".vscode", ".claude", ".cursor", ".agent", ".agents",
                ".windsurf", ".github", "site-packages", ".pytest_cache", ".mypy_cache"}
PADRAO_RAIZ = {"readme.md", "changelog.md", "license.md", "contributing.md", "code_of_conduct.md", "security.md",
               "agents.md", "claude.md", "gemini.md"}
ACOES = {"converter", "manter", "arquivar", "dividir"}
TIPOS_MIGRACAO = {"caracteristica", "implantacao", "decisao"}
RE_LINK = re.compile(r"(\[[^\]]*\]\()([^)\s]+?)(\))")


def listar_mds():
    if em_git():
        code, out = git("ls-files", "--cached", "--others", "--exclude-standard", "--", "*.md", "*.markdown")
        arquivos = {(RAIZ / l.strip()).resolve() for l in out.splitlines() if l.strip()}
    else:
        arquivos = {p.resolve() for p in RAIZ.rglob("*.md")}
    res = []
    for p in sorted(arquivos):
        if not p.exists():
            continue
        partes = p.relative_to(RAIZ).parts
        if any(x in EXCLUIR_DIRS for x in partes[:-1]):
            continue
        res.append(p)
    return res


def links_md(corpo, origem):
    out = []
    for m in RE_LINK.finditer(corpo):
        alvo = m.group(2)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", alvo) or alvo.startswith("#"):
            continue
        caminho = alvo.split("#", 1)[0]
        if not caminho.lower().endswith((".md", ".markdown")):
            continue
        p = (origem.parent / caminho).resolve()
        if _dentro(p, RAIZ):
            out.append(rel(p))
    return sorted(set(out))


def analisar_md(p):
    texto = ler(p)
    fm, corpo, tem = separar(texto)
    h1 = next((l[2:].strip() for l in corpo.split("\n") if l.startswith("# ")), None)
    secoes = [l.strip() for l in corpo.split("\n") if re.match(r"^#{2,3}\s", l)]
    feitos = len(re.findall(r"^\s*[-*]\s+\[[xX]\]", corpo, re.M))
    abertos = len(re.findall(r"^\s*[-*]\s+\[ \]", corpo, re.M))
    previa = re.sub(r"\s+", " ", re.sub(r"(?m)^#.*$", "", corpo)).strip()[:300]
    chaves = None
    if tem:
        try:
            chaves = sorted(parse_yaml(fm).keys())
        except ValueError:
            chaves = ["(frontmatter não reconhecido)"]
    origem = rel(p)
    sug = "manter" if ("/" not in origem and Path(origem).name.lower() in PADRAO_RAIZ) else None
    return {"origem": origem, "tokens": len(texto) // 4, "titulo": h1 or p.stem, "secoes": secoes[:20],
            "frontmatter": chaves, "checklist": [feitos, abertos], "links": links_md(corpo, p), "previa": previa,
            "sugestao": sug}


def carregar_json(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def cmd_migrar(a):
    return {"inventario": mig_inventario, "lote": mig_lote, "classificar": mig_classificar,
            "pendentes": mig_pendentes, "aplicar": mig_aplicar}[a.acao](a)


def mig_inventario(a):
    proprios = {"agents.md", "claude.md", "gemini.md"}
    itens = [analisar_md(p) for p in listar_mds()
             if not (p.parent == RAIZ and p.name.lower() in proprios)]
    escrever(MIG / "inventario.json", json.dumps(itens, ensure_ascii=False, indent=1) + "\n")
    plano = carregar_json(MIG / "plano.json", {})
    auto = 0
    for x in itens:
        if x["sugestao"] == "manter" and x["origem"] not in plano:
            plano[x["origem"]] = {"origem": x["origem"], "acao": "manter", "auto": True}
            auto += 1
    if auto:
        escrever(MIG / "plano.json", json.dumps(dict(sorted(plano.items())), ensure_ascii=False, indent=1) + "\n")
        print(f"{auto} arquivo(s) padrão da raiz (README, CHANGELOG...) marcados como manter. Dá para mudar com ctx migrar classificar.")
    total = sum(x["tokens"] for x in itens)
    pastas = {}
    for x in itens:
        pasta = x["origem"].rsplit("/", 1)[0] if "/" in x["origem"] else "(raiz)"
        n, t = pastas.get(pasta, (0, 0))
        pastas[pasta] = (n + 1, t + x["tokens"])
    linhas = ["# Inventário de MDs", "", f"{len(itens)} arquivos, ~{total} tokens no total.", "", "## Por pasta", ""]
    for pasta, (n, t) in sorted(pastas.items()):
        linhas.append(f"- {pasta}/: {n} arquivo(s), ~{t} tokens")
    sug = [x for x in itens if x["sugestao"]]
    if sug:
        linhas += ["", "## Sugestões automáticas", ""] + [f"- {x['origem']}: {x['sugestao']}" for x in sug]
    escrever(MIG / "inventario.md", "\n".join(linhas) + "\n")
    print(f"Inventário: {len(itens)} MDs, ~{total} tokens. Veja {rel(MIG / 'inventario.md')}.")
    print("Próximo passo: cadastre as subcategorias e classifique em lotes (ctx migrar lote).")
    return 0


def _inventario():
    inv = carregar_json(MIG / "inventario.json", None)
    if inv is None:
        falhar("rode primeiro: python contexto/ctx.py migrar inventario")
    return inv


def mig_pendentes(a):
    inv = _inventario()
    plano = carregar_json(MIG / "plano.json", {})
    pend = [x["origem"] for x in inv if x["origem"] not in plano]
    print(f"{len(inv) - len(pend)}/{len(inv)} classificados, {len(pend)} pendentes.")
    return 0


def mig_lote(a):
    inv = _inventario()
    plano = carregar_json(MIG / "plano.json", {})
    pend = [x for x in inv if x["origem"] not in plano]
    print(f"{len(pend)} arquivo(s) sem classificação. Mostrando {min(a.tamanho, len(pend))}.\n")
    for x in pend[:a.tamanho]:
        print(f"## {x['origem']}  (~{x['tokens']} tokens)")
        print(f"título: {x['titulo']}")
        if x["secoes"]:
            print(f"seções: {' | '.join(x['secoes'][:12])}")
        if any(x["checklist"]):
            print(f"checklist: {x['checklist'][0]} feitos, {x['checklist'][1]} abertos")
        if x["frontmatter"]:
            print(f"frontmatter atual: {', '.join(x['frontmatter'])}")
        if x["links"]:
            print(f"links para: {', '.join(x['links'][:8])}")
        if x["sugestao"]:
            print(f"sugestão: {x['sugestao']}")
        print(f"prévia: {x['previa']}\n")
    return 0


def _checar_parte(e, reg, onde, erros):
    tipo = e.get("tipo")
    if tipo not in TIPOS_MIGRACAO:
        erros.append(f"{onde}: tipo deve ser caracteristica, implantacao ou decisao")
        return
    if not e.get("titulo"):
        erros.append(f"{onde}: falta titulo")
    if tipo == "caracteristica":
        if str(e.get("categoria", "")).upper() not in reg["categorias"]:
            erros.append(f"{onde}: categoria '{e.get('categoria')}' não cadastrada")
        if str(e.get("subcategoria", "")).upper() not in reg["subcategorias"]:
            erros.append(f"{onde}: subcategoria '{e.get('subcategoria')}' não cadastrada")
    if tipo == "implantacao" and str(e.get("subcategoria", "")).upper() not in reg["subcategorias"]:
        erros.append(f"{onde}: subcategoria '{e.get('subcategoria')}' não cadastrada")
    if tipo == "decisao" and e.get("subcategoria") and str(e["subcategoria"]).upper() not in reg["subcategorias"]:
        erros.append(f"{onde}: subcategoria '{e.get('subcategoria')}' não cadastrada")
    imp = e.get("importancia", 3)
    if not (isinstance(imp, int) and 1 <= imp <= 5):
        erros.append(f"{onde}: importancia deve ser de 1 a 5")


def mig_classificar(a):
    inv = {x["origem"]: x for x in _inventario()}
    reg = carregar_registro()
    if a.de_arquivo:
        entradas = json.loads(Path(a.de_arquivo).read_text(encoding="utf-8"))
        if isinstance(entradas, dict):
            entradas = [entradas]
    else:
        if not a.origem or not a.acao_mig:
            falhar("use --de-arquivo lote.json, ou --origem caminho.md --acao converter|manter|arquivar ...")
        e = {"origem": a.origem, "acao": a.acao_mig}
        for campo in ("tipo", "categoria", "subcategoria", "titulo", "galho", "status"):
            if getattr(a, campo, None):
                e[campo] = getattr(a, campo)
        if a.importancia:
            e["importancia"] = a.importancia
        entradas = [e]
    erros = []
    for e in entradas:
        o = e.get("origem")
        if o not in inv:
            erros.append(f"{o}: não está no inventário")
            continue
        acao = e.get("acao")
        if acao not in ACOES:
            erros.append(f"{o}: acao deve ser converter, manter, arquivar ou dividir")
            continue
        if acao == "converter":
            _checar_parte(e, reg, o, erros)
        if acao == "dividir":
            partes = e.get("partes") or []
            if len(partes) < 2:
                erros.append(f"{o}: dividir precisa de pelo menos 2 partes")
            secoes_arquivo = {norm(re.sub(r"^#+\s*", "", s)) for s in inv[o]["secoes"] if s.startswith("## ")}
            usadas = []
            for k, p in enumerate(partes, 1):
                _checar_parte(p, reg, f"{o} parte {k}", erros)
                for s in p.get("secoes") or []:
                    usadas.append(norm(s))
                    if norm(s) not in secoes_arquivo:
                        erros.append(f"{o} parte {k}: seção '{s}' não existe (use os títulos das seções ##)")
            faltando = secoes_arquivo - set(usadas)
            if faltando:
                erros.append(f"{o}: seções sem parte definida: {', '.join(sorted(faltando))}")
    if erros:
        print("Nada foi salvo. Corrija:", file=sys.stderr)
        for e in erros:
            print(f"- {e}", file=sys.stderr)
        return 1
    plano = carregar_json(MIG / "plano.json", {})
    for e in entradas:
        plano[e["origem"]] = e
    escrever(MIG / "plano.json", json.dumps(dict(sorted(plano.items())), ensure_ascii=False, indent=1) + "\n")
    print(f"{len(entradas)} classificação(ões) salvas. {len(plano)}/{len(inv)} classificados.")
    return 0


def _dividir_corpo(corpo, partes):
    linhas = corpo.split("\n")
    intro, blocos, atual = [], [], None
    for l in linhas:
        if l.startswith("## "):
            atual = [norm(l[3:]), [l]]
            blocos.append(atual)
        elif atual is None:
            if not l.startswith("# "):
                intro.append(l)
        else:
            atual[1].append(l)
    out = []
    for k, p in enumerate(partes):
        alvo = [norm(s) for s in p.get("secoes") or []]
        texto = [f"# {p['titulo']}", ""]
        if k == 0 and "\n".join(intro).strip():
            texto += ["\n".join(intro).strip(), ""]
        for nome, ls in blocos:
            if nome in alvo:
                texto += ["\n".join(ls).strip(), ""]
        out.append((p, "\n".join(texto).rstrip() + "\n", [s for s in p.get("secoes") or []]))
    return out


def _garantir_h1(corpo, titulo):
    if re.search(r"(?m)^# ", corpo):
        return corpo
    return f"# {titulo}\n\n" + corpo.lstrip("\n")


def _extrair_etapas(corpo, did, etapas_plano):
    if etapas_plano:
        etapas = []
        for n, x in enumerate(etapas_plano, 1):
            e = {"id": f"{did}.{n}", "titulo": x["titulo"], "status": x.get("status", "pendente"), "teste": x.get("teste", "")}
            if e["status"] == "concluida":
                e["migrada"] = True
            etapas.append(e)
        return etapas, corpo
    linhas, etapas = corpo.split("\n"), []
    base, n_top, n_mini = None, 0, 0
    for i, l in enumerate(linhas):
        m = re.match(r"^(\s*)[-*]\s+\[([ xX])\]\s+(.*)$", l)
        if not m:
            continue
        ind = len(m.group(1).replace("\t", "    "))
        if base is None or ind <= base or n_top == 0:
            base = ind if (base is None or ind < base) else base
            n_top, n_mini = n_top + 1, 0
            eid = f"{did}.{n_top}"
        else:
            n_mini += 1
            eid = f"{did}.{n_top}.{n_mini}"
        feito = m.group(2).lower() == "x"
        e = {"id": eid, "titulo": (m.group(3).strip()[:150] or f"Etapa {eid}"),
             "status": "concluida" if feito else "pendente", "teste": ""}
        if feito:
            e["migrada"] = True
        etapas.append(e)
        linhas[i] = f"{m.group(1)}- ({eid}) {m.group(3).strip()}"
    for e in etapas:
        if e["status"] == "concluida" and any(pai_etapa(x["id"]) == e["id"] and x["status"] != "concluida" for x in etapas):
            e["status"] = "pendente"
            e.pop("migrada", None)
    return etapas, "\n".join(linhas)


def mig_aplicar(a):
    inv = _inventario()
    plano = carregar_json(MIG / "plano.json", {})
    reg = carregar_registro()
    faltando = [x["origem"] for x in inv if x["origem"] not in plano]
    if faltando:
        falhar(f"{len(faltando)} arquivo(s) sem classificação, ex.: {', '.join(faltando[:10])}. Use ctx migrar lote.")
    git_ok = em_git()
    if git_ok and not a.simular and not a.forcar:
        sujos = [l for l in git("status", "--porcelain")[1].splitlines() if l.strip() and "contexto/" not in l]
        if sujos:
            falhar("há mudanças não commitadas fora de contexto/. Faça commit (ou use --forcar) antes de migrar.")
    docs = carregar_docs()
    usados_ids = []
    def gerar_id(prefixo):
        novo = proximo_id(prefixo, docs, usados_ids)
        usados_ids.append(novo)
        return novo

    novos, mapa, avisos = [], {}, []
    for origem in sorted(plano):
        e = plano[origem]
        if e["acao"] == "manter":
            continue
        src = RAIZ / origem
        if not src.exists():
            avisos.append(f"{origem}: não existe mais; ignorado")
            continue
        if e["acao"] == "arquivar":
            destino = ARQ / origem
            novos.append({"acao": "arquivar", "origem": origem, "destino": destino})
            mapa[origem] = rel(destino)
            continue
        fm, corpo, tem = separar(ler(src))
        meta_antiga, fm_bruto = {}, ""
        if tem:
            try:
                meta_antiga = parse_yaml(fm)
            except ValueError:
                fm_bruto = fm
        partes = [(e, corpo, [])] if e["acao"] == "converter" else _dividir_corpo(corpo, e["partes"])
        for k, (p, pcorpo, secoes) in enumerate(partes):
            tipo = p["tipo"]
            sub = str(p.get("subcategoria") or "").upper() or None
            if tipo == "caracteristica":
                cat = str(p["categoria"]).upper()
                did = gerar_id(f"{cat}-{sub}-")
                destino = CAR / cat / sub / f"{did}-{slug(p['titulo'])}.md"
                meta = {"id": did, "tipo": tipo, "categoria": cat, "subcategoria": sub, "titulo": p["titulo"],
                        "importancia": p.get("importancia", 3), "status": "ativa", "substituida_por": None,
                        "sinonimos": p.get("sinonimos", []), "refs": [], "skills": p.get("skills", []), "criado": HOJE}
            elif tipo == "implantacao":
                did = gerar_id(f"IMP-{sub}-")
                destino = IMP / sub / f"{did}-{slug(p['titulo'])}.md"
                meta = {"id": did, "tipo": tipo, "subcategoria": sub, "titulo": p["titulo"],
                        "galho": p.get("galho") or f"{sub}-01", "importancia": p.get("importancia", 3),
                        "status": "pendente", "marco": p.get("marco"), "prazo": p.get("prazo"), "depende_de": [],
                        "refs": [], "skills": p.get("skills", []), "criado": HOJE}
            else:
                did = gerar_id("ADR-")
                destino = DEC / f"{did}-{slug(p['titulo'])}.md"
                meta = {"id": did, "tipo": tipo, "titulo": p["titulo"], "status": p.get("status", "aceita"),
                        "subcategoria": sub, "refs": [], "criado": HOJE}
            meta["origem"] = origem + (f"#{slug(secoes[0])}" if secoes and e["acao"] == "dividir" else "")
            if k == 0:
                for ck, cv in meta_antiga.items():
                    if ck not in meta:
                        meta[ck] = cv
            pcorpo = _garantir_h1(pcorpo, p["titulo"])
            if tipo == "caracteristica" and secao(pcorpo, "Conteúdo") is None:
                linhas_c = [("#" + l) if re.match(r"^##\s", l) else l for l in pcorpo.split("\n")]
                pos = next((i for i, l in enumerate(linhas_c) if l.startswith("# ")), -1)
                linhas_c[pos + 1:pos + 1] = ["", "## Conteúdo"]
                pcorpo = "\n".join(linhas_c)
            if tipo == "implantacao":
                etapas, pcorpo = _extrair_etapas(pcorpo, did, p.get("etapas"))
                meta["etapas"] = etapas
                if etapas and all(x["status"] == "concluida" for x in etapas):
                    meta["status"] = "concluida"
                elif any(x["status"] == "concluida" for x in etapas):
                    meta["status"] = "em_andamento"
            if fm_bruto:
                pcorpo += f"\n\n## Frontmatter original\n\n```yaml\n{fm_bruto}\n```\n"
            novos.append({"acao": e["acao"], "origem": origem, "destino": destino, "meta": meta, "corpo": pcorpo,
                          "refs_plano": p.get("refs", []), "principal": k == 0})
            if k == 0:
                mapa[origem] = rel(destino)
            for s in secoes:
                mapa[f"{origem}#{slug(s)}"] = rel(destino)

    # refs a partir de links e do plano
    id_por_destino = {rel(n["destino"]): n["meta"]["id"] for n in novos if "meta" in n}
    tipo_por_id = {n["meta"]["id"]: n["meta"]["tipo"] for n in novos if "meta" in n}
    for d in docs:
        if d.id:
            tipo_por_id.setdefault(d.id, d.tipo)
    for n in novos:
        if "meta" not in n:
            continue
        refs = []
        for alvo in links_md(n["corpo"], RAIZ / n["origem"]):
            novo_alvo = mapa.get(alvo)
            rid = id_por_destino.get(novo_alvo) if novo_alvo else None
            if rid and rid != n["meta"]["id"] and tipo_por_id.get(rid) in ("caracteristica", "decisao"):
                refs.append(rid)
        for r in n.get("refs_plano") or []:
            rid = id_por_destino.get(mapa.get(r, "")) or (r if r in tipo_por_id else None)
            if rid and rid != n["meta"]["id"]:
                refs.append(rid)
        n["meta"]["refs"] = sorted(set(refs))

    def reescrever(corpo, origem_rel_antigo, destino_novo):
        def troca(m):
            alvo = m.group(2)
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", alvo) or alvo.startswith("#"):
                return m.group(0)
            caminho, _, ancora = alvo.partition("#")
            if not caminho.lower().endswith((".md", ".markdown")):
                return m.group(0)
            antigo = rel((RAIZ / origem_rel_antigo).parent / caminho)
            novo = mapa.get(f"{antigo}#{ancora}") or mapa.get(antigo) or antigo
            if not (RAIZ / novo).exists() and novo == antigo and antigo not in [x["origem"] for x in inv]:
                return m.group(0)
            caminho_novo = os.path.relpath(RAIZ / novo, Path(destino_novo).parent).replace("\\", "/")
            return m.group(1) + caminho_novo + (f"#{ancora}" if ancora else "") + m.group(3)
        return RE_LINK.sub(troca, corpo)

    for n in novos:
        if "meta" in n:
            n["corpo"] = reescrever(n["corpo"], n["origem"], n["destino"])

    resumo = {}
    for n in novos:
        chave = n["acao"] if "meta" not in n else f"{n['acao']} -> {n['meta']['tipo']}"
        resumo[chave] = resumo.get(chave, 0) + 1
    print("Plano de migração:" if a.simular else "Migração:")
    for k, v in sorted(resumo.items()):
        print(f"- {k}: {v}")
    print(f"- manter: {sum(1 for e in plano.values() if e['acao'] == 'manter')}")
    if a.simular:
        for n in novos[:40]:
            print(f"  {n['origem']} -> {rel(n['destino'])}")
        if len(novos) > 40:
            print(f"  ... e mais {len(novos) - 40}")
        print("\nSimulação: nada foi alterado. Rode sem --simular para aplicar.")
        return 0

    def rastreado(origem):
        return git_ok and git("ls-files", "--error-unmatch", "--", origem)[0] == 0

    feitos_origem = set()
    movidos = 0
    for n in novos:
        destino = n["destino"]
        destino.parent.mkdir(parents=True, exist_ok=True)
        src = RAIZ / n["origem"]
        if n["acao"] in ("arquivar", "converter"):
            if rastreado(n["origem"]):
                code, out = git("mv", "--", n["origem"], rel(destino))
                if code != 0:
                    falhar(f"git mv falhou para {n['origem']}: {out}")
                movidos += 1
            elif git_ok:
                shutil.move(str(src), str(destino))
            else:
                shutil.copy2(str(src), str(destino))
    if git_ok and movidos:
        marca = CTX / ".estado" / "migrando"
        escrever(marca, HOJE + "\n")
        code, out = git("commit", "-q", "-m", "Migração para o Método Galhos (1/2): move os MDs sem alterar o conteúdo",
                        "-m", "Commit separado para o git reconhecer as renomeações e preservar o histórico de cada arquivo.")
        marca.unlink()
        if code != 0:
            avisos.append(f"o commit do passo 1 não foi feito ({out.strip()[:200]}); o histórico pode não seguir as renomeações")
    for n in novos:
        if n["acao"] in ("converter", "dividir"):
            escrever(n["destino"], "---\n" + montar_fm(n["meta"]) + "\n---\n\n" + n["corpo"].lstrip("\n"))
        if n["acao"] == "dividir":
            feitos_origem.add(n["origem"])
    for origem in feitos_origem:
        if git_ok:
            if rastreado(origem):
                git("rm", "-q", "--", origem)
            elif (RAIZ / origem).exists():
                (RAIZ / origem).unlink()
    if not git_ok:
        avisos.append("projeto fora do git: os originais foram copiados e continuam no lugar; apague-os depois de revisar")

    for origem, e in plano.items():
        if e["acao"] == "manter" and (RAIZ / origem).exists():
            texto = ler(RAIZ / origem)
            novo = reescrever(texto, origem, RAIZ / origem)
            if novo != texto:
                escrever(RAIZ / origem, novo)

    escrever(MIG / "mapa.json", json.dumps(dict(sorted(mapa.items())), ensure_ascii=False, indent=1) + "\n")
    rel_linhas = ["# Relatório da migração", "", f"Data: {HOJE}", ""] + [f"- {k}: {v}" for k, v in sorted(resumo.items())]
    rel_linhas += ["", "## De → para", ""] + [f"- {n['origem']} → {rel(n['destino'])}" for n in novos]
    if avisos:
        rel_linhas += ["", "## Avisos", ""] + [f"- {x}" for x in avisos]
    escrever(MIG / "relatorio.md", "\n".join(rel_linhas) + "\n")
    docs = carregar_docs()
    escrever_indices(docs, reg)
    erros, avs = validar(docs, reg)
    print(f"\n{len(novos)} arquivo(s) migrados. Relatório: {rel(MIG / 'relatorio.md')}")
    for x in avisos:
        print(f"Aviso: {x}")
    print(f"Validação: {len(erros)} erro(s), {len(avs)} aviso(s). Rode python contexto/ctx.py validar para ver os detalhes.")
    if git_ok and not erros:
        git("add", "-A")
        code, out = git("commit", "-q", "-m", "Migração para o Método Galhos (2/2): metadados, links e índices")
        print("Commits feitos: passo 1 (mover) e passo 2 (conteúdo)." if code == 0 else f"Commit do passo 2 não foi feito: {out.strip()[:200]}")
    elif git_ok:
        print("Corrija os erros e faça o commit do passo 2: git add -A && git commit -m \"Migração (2/2)\"")
    return 1 if erros else 0


# ---------------------------------------------------------------- CLI

def main(argv=None):
    p = argparse.ArgumentParser(prog="ctx", description="Ferramenta do Método Galhos (versão " + VERSAO + ").")
    s = p.add_subparsers(dest="cmd", required=True)

    x = s.add_parser("indexar", help="gera contexto/indices/ (índices, árvore, histórico, commits)")
    x.set_defaults(f=cmd_indexar)
    x = s.add_parser("validar", help="confere IDs, referências, status, etapas e índices")
    x.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    x.add_argument("--hook-git", action="store_true", help=argparse.SUPPRESS)
    x.add_argument("--sem-avisos", action="store_true")
    x.set_defaults(f=cmd_validar)

    for nome, secao_reg in (("categoria", "categorias"), ("subcategoria", "subcategorias")):
        x = s.add_parser(nome, help=f"cadastra ou lista {secao_reg} (com checagem de duplicadas)")
        x.add_argument("acao", choices=["add", "listar"])
        x.add_argument("codigo", nargs="?")
        x.add_argument("nome", nargs="?")
        x.add_argument("--sinonimos", help="separados por vírgula")
        x.add_argument("--forcar", action="store_true", help="cadastra mesmo se parecer duplicada")
        x.set_defaults(f=lambda a, sr=secao_reg: cmd_cadastro(a, sr))

    x = s.add_parser("novo", help="cria um MD com ID e frontmatter")
    n = x.add_subparsers(dest="tipo", required=True)
    c = n.add_parser("caracteristica")
    c.add_argument("--categoria", required=True)
    c.add_argument("--subcategoria", required=True)
    c.add_argument("--titulo", required=True)
    c.add_argument("--importancia", type=int, default=3, choices=range(1, 6))
    c.add_argument("--tema", help="nível extra dentro da subcategoria, ex.: Dashboard")
    c.add_argument("--protegida", action="store_true", help="regra que só muda com aprovação explícita da pessoa")
    c.add_argument("--sempre", action="store_true", help="invariante global: entra automaticamente em todo pacote de etapa (use pouco)")
    c.add_argument("--aplica-em", dest="aplica_em", help="subcategorias ou caminhos que injetam esta regra automaticamente, ex.: ARQ,src/api/**")
    c.add_argument("--sinonimos")
    c.add_argument("--refs")
    c.add_argument("--skills")
    c = n.add_parser("implantacao")
    c.add_argument("--subcategoria", required=True)
    c.add_argument("--titulo", required=True)
    c.add_argument("--galho")
    c.add_argument("--importancia", type=int, default=3, choices=range(1, 6))
    c.add_argument("--prazo", help="AAAA-MM-DD")
    c.add_argument("--marco", help="ex.: MVP, Lançamento, Fase 2")
    c.add_argument("--depende-de", dest="depende_de", help="IDs de implantações que precisam terminar antes")
    c.add_argument("--escopo", help="caminhos/globs que esta implantação pode alterar, ex.: src/api/**,tests/api/**")
    c.add_argument("--spike", action="store_true", help="galho de exploração/protótipo leve (sem burocracia de aceite/teste fixo)")
    c.add_argument("--teste-integracao", dest="teste_integracao", help="comando de integração rodado ao fechar o galho (ctx galho integrar)")
    c.add_argument("--refs", help="IDs das características/decisões que a implantação usa, separados por vírgula")
    c.add_argument("--skills")
    c.add_argument("--etapa", action="append",
                   help="'Título | comando de teste (ou verificar: o que conferir) | critério de aceite' (repita; comece com '>' para mini-etapa da anterior)")
    c = n.add_parser("decisao")
    c.add_argument("--titulo", required=True)
    c.add_argument("--status", choices=sorted(STATUS["decisao"]))
    c.add_argument("--subcategoria")
    c.add_argument("--refs")
    c = n.add_parser("aprendizado")
    c.add_argument("--implantacao", required=True)
    c.add_argument("--titulo", required=True)
    c.add_argument("--vira-regra", dest="vira_regra", help="IDs de características criadas/alteradas por este aprendizado")
    c.add_argument("--refs")
    x.set_defaults(f=cmd_novo)

    x = s.add_parser("etapa", help="etapas e mini-etapas: add, status, editar, ativas, liberar")
    es = x.add_subparsers(dest="acao", required=True)
    c = es.add_parser("add", help="nova etapa (ou mini-etapa com --dentro N)")
    c.add_argument("alvo", help="IMP-XX-0001")
    c.add_argument("--titulo", required=True)
    c.add_argument("--teste")
    c.add_argument("--verificacao")
    c.add_argument("--aceite", help="critério de aceite")
    c.add_argument("--refs", help="IDs que só esta etapa precisa (o pacote usa estes no lugar dos da implantação)")
    c.add_argument("--escopo", help="caminhos/globs que só esta etapa altera")
    c.add_argument("--dentro", help="número ou ID da etapa-tópico, para criar uma mini-etapa")
    c = es.add_parser("status", help="pendente, em_andamento ou bloqueada")
    c.add_argument("alvo")
    c.add_argument("status", choices=["pendente", "em_andamento", "bloqueada"])
    c = es.add_parser("editar", help="titulo, teste, verificacao, aceite, refs ou escopo de uma etapa")
    c.add_argument("alvo")
    c.add_argument("campos", nargs="+")
    es.add_parser("ativas", help="etapas em andamento (as de implantação travam as características)")
    c = es.add_parser("liberar", help="libera uma etapa ativa (ou todas)")
    c.add_argument("alvo", nargs="?")
    x.set_defaults(f=cmd_etapa)

    x = s.add_parser("buscar", help="acha MDs por assunto, ID ou sinônimo")
    x.add_argument("consulta")
    x.add_argument("--limite", type=int, default=8)
    x.add_argument("--tipo", choices=sorted(PASTA_DO_TIPO))
    x.set_defaults(f=cmd_buscar)
    x = s.add_parser("pacote", help="monta o contexto exato de uma etapa (etapa + características que ela usa)")
    x.add_argument("alvo")
    x.add_argument("--consulta", action="store_true", help="só lê: não marca a etapa como ativa")
    x.set_defaults(f=cmd_pacote)
    x = s.add_parser("proxima", help="mostra a próxima etapa aberta por importância")
    x.add_argument("--galho")
    x.add_argument("--todas", action="store_true")
    x.set_defaults(f=cmd_proxima)
    x = s.add_parser("status", help="resumo da árvore por galho")
    x.add_argument("--galho")
    x.set_defaults(f=cmd_status)
    x = s.add_parser("concluir", help="roda o teste da etapa; se passar, marca concluída e faz o commit")
    x.add_argument("etapa")
    x.add_argument("--verificado", help="o que foi conferido, quando a etapa não tem teste automático")
    x.add_argument("--aprovado", help="aprovação da pessoa, exigida quando a implantação muda uma característica protegida")
    x.add_argument("--sem-commit", action="store_true")
    x.add_argument("--timeout", type=int, default=1800)
    x.set_defaults(f=cmd_concluir)
    x = s.add_parser("obsoleta", help="torna uma característica obsoleta e aponta a substituta")
    x.add_argument("id")
    x.add_argument("--por", required=True)
    x.add_argument("--motivo")
    x.add_argument("--aprovado", help="aprovação da pessoa (exigida se a característica for protegida)")
    x.add_argument("--forcar", action="store_true", help="ignora a trava de etapa ativa")
    x.set_defaults(f=cmd_obsoleta)
    x = s.add_parser("impacto", help="mostra o que depende de uma característica ou decisão")
    x.add_argument("id")
    x.add_argument("--reavaliar", action="store_true", help="reabre as implantações concluídas afetadas com uma etapa de reavaliação")
    x.set_defaults(f=cmd_impacto)
    x = s.add_parser("rastrear", help="liga código e etapas: ctx rastrear IMP-XX-0001.2 ou ctx rastrear caminho/arquivo")
    x.add_argument("alvo")
    x.set_defaults(f=cmd_rastrear)
    x = s.add_parser("auditar", help="acha commits fora do fluxo em arquivos de etapas concluídas")
    x.set_defaults(f=cmd_auditar)
    x = s.add_parser("podar", help="aponta características sem uso e subcategorias vazias")
    x.add_argument("--dias", type=int, default=90)
    x.set_defaults(f=cmd_podar)
    x = s.add_parser("testar-busca", help="roda contexto/testes-busca.json")
    x.set_defaults(f=cmd_testar_busca)
    x = s.add_parser("editar", help="muda campos com validação, ex.: ctx editar IMP-BD-0001 prazo=2027-03-01 importancia=1")
    x.add_argument("id")
    x.add_argument("campos", nargs="+", help="campo=valor (listas separadas por vírgula; vazio limpa o campo)")
    x.add_argument("--motivo", help="registra o motivo no histórico do MD")
    x.add_argument("--aprovado", help="aprovação da pessoa (exigida se a característica for protegida)")
    x.add_argument("--forcar", action="store_true", help="ignora a trava de etapa ativa")
    x.set_defaults(f=cmd_editar)
    x = s.add_parser("registrar", help="adiciona uma linha datada no histórico de um MD")
    x.add_argument("id")
    x.add_argument("texto")
    x.set_defaults(f=cmd_registrar)
    x = s.add_parser("conteudo", help="adiciona ou remove um item do Conteúdo de uma característica, com histórico e impacto")
    x.add_argument("id")
    x.add_argument("op", choices=["adicionar", "remover"])
    x.add_argument("texto")
    x.add_argument("--motivo")
    x.add_argument("--aprovado", help="aprovação da pessoa (exigida se a característica for protegida)")
    x.add_argument("--forcar", action="store_true", help="ignora a trava de etapa ativa")
    x.set_defaults(f=cmd_conteudo)
    x = s.add_parser("descoberta", help="cria (ou mostra) a implantação de arquitetura inicial (modo completo ou rápido)")
    x.add_argument("--existente", action="store_true", help="para projeto em andamento: fases viram diagnóstico")
    x.add_argument("--iniciar", action="store_true", help="cria a implantação de arquitetura inicial (sem isso, só mostra o status)")
    x.add_argument("--modo", choices=["completo", "rapido"], default="completo", help="completo (10 fases) ou rapido (3 fases para MVP/descoberta)")
    x.add_argument("--expandir", action="store_true", help="adiciona as fases restantes a uma descoberta criada em modo rapido")
    x.add_argument("--prazo")
    x.set_defaults(f=cmd_descoberta)
    x = s.add_parser("galho", help="paralelismo seguro: checar escopos/contratos, gerenciar contratos e integrar galho")
    gs = x.add_subparsers(dest="acao", required=True)
    gs.add_parser("checar", help="detecta sobreposição de escopo e contratos compartilhados entre galhos paralelos")
    c = gs.add_parser("integrar", help="portão de integração: roda validação e testes de integração antes do merge do galho")
    c.add_argument("alvo", help="nome do galho, ex.: BACK-01")
    c.add_argument("--teste", help="comando extra de teste de integração")
    c.add_argument("--base", help="branch principal que precisa estar mesclada no galho (padrão: main ou master)")
    c.add_argument("--sem-teste", dest="sem_teste", action="store_true",
                   help="aceita passar só com a validação quando não houver teste de integração")
    c.add_argument("--timeout", type=int, default=1800)
    c = gs.add_parser("contratos", help="lista, adiciona ou remove padrões de contratos compartilhados (contract-first)")
    c.add_argument("subacao", nargs="?", choices=["listar", "add", "remover"], default="listar")
    c.add_argument("padrao", nargs="?", help="ex.: schema/**, types/**, openapi/**")
    x.set_defaults(f=cmd_galho)
    x = s.add_parser("reconciliar", help="via expressa (hotfix): gera rascunho de atualização dos MDs a partir do git diff")
    x.add_argument("--status", action="store_true", help="mostra commits de hotfix ou fora do fluxo pendentes")
    x.add_argument("--substituir", action="store_true", help="gera de novo o rascunho de hoje")
    x.add_argument("--marcar", help="hash do commit já revisado/reconciliado")
    x.add_argument("--id", help="MD cujo Histórico recebe o registro de reconciliação (com --marcar)")
    x.add_argument("--nota", help="resumo curto do que foi feito ou por que foi dispensado (com --marcar)")
    x.set_defaults(f=cmd_reconciliar)
    x = s.add_parser("cronograma", help="marcos, prazos, dependências e alertas de atraso")
    x.set_defaults(f=cmd_cronograma)
    x = s.add_parser("resumo", help="visão geral do projeto em uma tela")
    x.set_defaults(f=cmd_resumo)
    x = s.add_parser("consolidar", help="junta as evidências do período para a IA propor melhorias e a pessoa decidir")
    x.add_argument("--desde", help="AAAA-MM-DD (padrão: a data da última consolidação)")
    x.add_argument("--dias", type=int, default=90, help="sem uso há quantos dias conta como possivelmente desatualizada")
    x.add_argument("--status", action="store_true", help="mostra a última consolidação e as propostas sem decisão")
    x.add_argument("--substituir", action="store_true", help="gera de novo a consolidação de hoje")
    x.add_argument("--criterios", action="store_true", help="só cria contexto/consolidacoes/criterios.md, se faltar")
    x.set_defaults(f=cmd_consolidar)
    x = s.add_parser("skills", help="skills citadas nos MDs e skills do projeto sem uso")
    x.set_defaults(f=cmd_skills)

    x = s.add_parser("migrar", help="organiza os MDs de um projeto existente no padrão")
    x.add_argument("acao", choices=["inventario", "lote", "classificar", "pendentes", "aplicar"])
    x.add_argument("--tamanho", type=int, default=30, help="lote: quantos arquivos mostrar")
    x.add_argument("--de-arquivo", help="classificar: JSON com uma lista de classificações")
    x.add_argument("--origem")
    x.add_argument("--acao", dest="acao_mig", choices=sorted(ACOES))
    x.add_argument("--tipo", choices=sorted(TIPOS_MIGRACAO))
    x.add_argument("--categoria")
    x.add_argument("--subcategoria")
    x.add_argument("--titulo")
    x.add_argument("--galho")
    x.add_argument("--status")
    x.add_argument("--importancia", type=int)
    x.add_argument("--simular", action="store_true", help="aplicar: mostra o plano sem alterar nada")
    x.add_argument("--forcar", action="store_true", help="aplicar: ignora mudanças não commitadas")
    x.set_defaults(f=cmd_migrar)

    x = s.add_parser("hook-guarda", help="uso interno: hook do Claude Code antes de editar")
    x.set_defaults(f=cmd_hook_guarda)
    x = s.add_parser("hook-pos-edicao", help="uso interno: hook do Claude Code depois de editar")
    x.set_defaults(f=cmd_hook_pos)

    a = p.parse_args(argv)
    return a.f(a) or 0


if __name__ == "__main__":
    sys.exit(main())
