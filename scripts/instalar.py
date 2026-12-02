#!/usr/bin/env python3
"""Instala ou atualiza o kit do Método Galhos num projeto.

Uso: python instalar.py <raiz-do-projeto> [--enxuto] [--git-init] [--sem-hooks] [--ferramentas gemini,cursor,copilot]

- Com --enxuto (nível 1): cria só AGENTS.md, regras/objetivos.md, regras/seguranca.md,
  decisoes/ADR-0001-modelo.md e planos/IMP-01-mvp.md, sem contexto/ nem scripts. Nunca sobrescreve.
  Rodar depois sem --enxuto troca a seção do AGENTS.md pela completa (nível 2).
- Copia contexto/ctx.py (sempre atualiza: é a ferramenta) e, só se ainda não existirem,
  modelos, categorias.json e testes-busca.json (são do projeto: nunca sobrescreve).
- Cria ou atualiza o AGENTS.md (seção entre marcadores) e faz o CLAUDE.md importar o AGENTS.md.
- Cria arquivos de instrução de outras ferramentas que só apontam para o AGENTS.md (--ferramentas).
- Configura os hooks do Claude Code (.claude/settings.json), o pre-commit do git,
  o .gitignore do estado local e o .gitattributes (fim de linha LF no contexto).
- Nunca apaga nada do projeto.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KIT = Path(__file__).resolve().parent.parent / "assets" / "kit"
ENXUTO = Path(__file__).resolve().parent.parent / "assets" / "enxuto"
INI, FIM = "<!-- metodogalhos:inicio -->", "<!-- metodogalhos:fim -->"
MARCADORES_ANTIGOS = [("<!-- metodo-contexto:inicio -->", "<!-- metodo-contexto:fim -->")]
PRE_COMMIT = """#!/bin/sh
# metodogalhos: valida a estrutura do contexto antes de cada commit
if command -v python >/dev/null 2>&1; then PY=python; else PY=python3; fi
"$PY" contexto/ctx.py validar --hook-git || { echo "metodogalhos: corrija os erros acima (python contexto/ctx.py validar)"; exit 1; }
"""
APONTA = "Leia e siga o AGENTS.md na raiz do projeto antes de qualquer tarefa. Todo o contexto do projeto está em contexto/, organizado pelo Método Galhos."
APONTA_ENXUTO = ("Leia e siga o AGENTS.md na raiz do projeto antes de qualquer tarefa. "
                 "O contexto do projeto está em regras/, planos/ e decisoes/ (Método Galhos, nível 1).")


def ferramentas(aponta):
    return {
        "gemini": ("GEMINI.md", "@AGENTS.md\n\n" + aponta + "\n"),
        "cursor": (".cursor/rules/metodogalhos.mdc",
                   "---\ndescription: Método Galhos do projeto\nalwaysApply: true\n---\n\n" + aponta + "\n"),
        "copilot": (".github/copilot-instructions.md", aponta + "\n"),
    }


FERRAMENTAS = ferramentas(APONTA)
LEEM_AGENTS = ("codex", "opencode")  # leem o AGENTS.md direto, sem arquivo próprio


def escrever(p, texto):
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def garantir_linhas(p, linhas):
    atual = p.read_text(encoding="utf-8") if p.exists() else ""
    faltam = [l for l in linhas if l not in atual.splitlines()]
    if faltam:
        escrever(p, (atual.rstrip("\n") + "\n" if atual.strip() else "") + "\n".join(faltam) + "\n")
        return True
    return False


def importar_no_claude(raiz, feito):
    cl = raiz / "CLAUDE.md"
    if not cl.exists():
        escrever(cl, "@AGENTS.md\n")
        feito.append("CLAUDE.md (importa o AGENTS.md)")
    else:
        t = cl.read_text(encoding="utf-8")
        if "@AGENTS.md" not in t:
            escrever(cl, "@AGENTS.md\n\n" + t)
            feito.append("CLAUDE.md (passou a importar o AGENTS.md)")


def apontar_ferramentas(raiz, lista, feito, avisos, aponta=APONTA):
    modelos = ferramentas(aponta)
    for nome in [x.strip().lower() for x in lista.split(",") if x.strip()]:
        if nome in LEEM_AGENTS:
            feito.append(f"{nome}: lê o AGENTS.md direto, nada a criar")
            continue
        if nome not in modelos:
            avisos.append(f"ferramenta '{nome}' sem modelo pronto: crie o arquivo de instrução dela com a frase: {aponta}")
            continue
        caminho, conteudo = modelos[nome]
        p = raiz / caminho
        if nome == "cursor" and (raiz / ".cursor/rules/metodo-contexto.mdc").exists():
            continue
        if not p.exists():
            escrever(p, conteudo)
            feito.append(f"{caminho} (aponta para o AGENTS.md)")
        elif "AGENTS.md" not in p.read_text(encoding="utf-8", errors="ignore"):
            escrever(p, p.read_text(encoding="utf-8").rstrip() + "\n\n" + aponta + "\n")
            feito.append(f"{caminho} (passou a apontar para o AGENTS.md)")


def instalar_enxuto(raiz, a):
    """Nível 1: AGENTS.md curto + regras/, planos/ e decisoes/, sem contexto/ nem scripts. Nunca sobrescreve."""
    feito, avisos = [], []
    secao = (ENXUTO / "AGENTS.md").read_text(encoding="utf-8").strip() + "\n"
    ag = raiz / "AGENTS.md"
    if not ag.exists():
        escrever(ag, secao)
        feito.append("AGENTS.md")
    else:
        t = ag.read_text(encoding="utf-8")
        if INI in t or any(ini in t for ini, _ in MARCADORES_ANTIGOS):
            avisos.append("o AGENTS.md já tem a seção do método: mantido como está")
        else:
            escrever(ag, t.rstrip() + "\n\n" + secao)
            feito.append("AGENTS.md (seção do nível 1 adicionada ao final)")
    for p in sorted(ENXUTO.rglob("*.md")):
        r = p.relative_to(ENXUTO).as_posix()
        if r == "AGENTS.md":
            continue
        destino = raiz / r
        if destino.exists():
            avisos.append(f"{r} já existe: mantido")
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, destino)
        feito.append(r)
    importar_no_claude(raiz, feito)
    apontar_ferramentas(raiz, a.ferramentas, feito, avisos, APONTA_ENXUTO)
    if not (raiz / ".git").exists():
        if a.git_init:
            subprocess.run(["git", "init", "-q"], cwd=raiz)
            feito.append("git init")
        else:
            avisos.append("o projeto não está no git, e cada etapa fecha com um commit: rode git init (ou instalar.py --enxuto --git-init)")
    print("Nível 1 (enxuto) do Método Galhos instalado.")
    for f in feito:
        print(f"- {f}")
    if not feito:
        print("- nada a criar: os arquivos já existiam")
    for x in avisos:
        print(f"Aviso: {x}")
    print("Próximo passo: preencha regras/objetivos.md e regras/seguranca.md com a pessoa e quebre o MVP em etapas "
          "em planos/IMP-01-mvp.md.\nPara subir para o nível 2, rode este instalador sem --enxuto (a seção do AGENTS.md "
          "é trocada pela completa) e migre os MDs seguindo references/migracao.md.")


def main():
    ap = argparse.ArgumentParser(description="Instala ou atualiza o Método Galhos num projeto.")
    ap.add_argument("raiz", help="pasta raiz do projeto")
    ap.add_argument("--enxuto", action="store_true",
                    help="nível 1: só AGENTS.md + regras/, planos/ e decisoes/, sem contexto/ nem scripts")
    ap.add_argument("--git-init", action="store_true", help="roda git init se o projeto ainda não estiver no git")
    ap.add_argument("--sem-hooks", action="store_true", help="não configura hooks do Claude Code")
    ap.add_argument("--ferramentas", default="", help="outras IAs usadas no projeto: " + ", ".join(list(FERRAMENTAS) + list(LEEM_AGENTS)))
    a = ap.parse_args()

    raiz = Path(a.raiz).resolve()
    if not raiz.is_dir():
        sys.exit(f"ERRO: {raiz} não existe ou não é uma pasta")
    if a.enxuto:
        instalar_enxuto(raiz, a)
        return
    feito, avisos = [], []
    ctx = raiz / "contexto"

    for sub in ("caracteristicas", "implantacoes", "decisoes", "aprendizados", "indices", "modelos"):
        (ctx / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("caracteristicas", "implantacoes", "decisoes", "aprendizados"):
        pasta = ctx / sub
        if not any(pasta.iterdir()):
            (pasta / ".gitkeep").write_text("", encoding="utf-8")

    destino = ctx / "ctx.py"
    novo = (KIT / "ctx.py").read_bytes()
    if not destino.exists() or destino.read_bytes() != novo:
        destino.write_bytes(novo)
        feito.append("contexto/ctx.py")
    for nome in ("categorias.json", "testes-busca.json"):
        if not (ctx / nome).exists():
            shutil.copy2(KIT / nome, ctx / nome)
            feito.append(f"contexto/{nome}")
    for m in sorted((KIT / "modelos").glob("*.md")):
        if not (ctx / "modelos" / m.name).exists():
            shutil.copy2(m, ctx / "modelos" / m.name)
            feito.append(f"contexto/modelos/{m.name}")

    secao = (KIT / "AGENTS.md").read_text(encoding="utf-8").strip() + "\n"
    ag = raiz / "AGENTS.md"
    if not ag.exists():
        escrever(ag, secao)
        feito.append("AGENTS.md")
    else:
        t = ag.read_text(encoding="utf-8")
        for ini_v, fim_v in MARCADORES_ANTIGOS:
            t = t.replace(ini_v, INI).replace(fim_v, FIM)
        if INI in t and FIM in t:
            novo_t = t[:t.index(INI)] + secao.strip() + t[t.index(FIM) + len(FIM):]
            if novo_t != t:
                escrever(ag, novo_t)
                feito.append("AGENTS.md (seção do método atualizada)")
        else:
            escrever(ag, t.rstrip() + "\n\n" + secao)
            feito.append("AGENTS.md (seção do método adicionada ao final)")

    importar_no_claude(raiz, feito)
    apontar_ferramentas(raiz, a.ferramentas, feito, avisos)

    if garantir_linhas(raiz / ".gitignore", ["contexto/.estado/", "contexto/__pycache__/"]):
        feito.append(".gitignore (estado local do ctx fora do git)")
    if garantir_linhas(raiz / ".gitattributes", ["contexto/** text eol=lf", "AGENTS.md text eol=lf"]):
        feito.append(".gitattributes (fim de linha LF no contexto, sem diffs falsos no Windows)")

    if not a.sem_hooks:
        py = "python" if os.name == "nt" else "python3"
        sp = raiz / ".claude" / "settings.json"
        cfg = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        hooks = cfg.setdefault("hooks", {})

        def garante(evento, sub):
            lst = hooks.setdefault(evento, [])
            for bloco in lst:
                for h in bloco.get("hooks", []):
                    if "contexto/ctx.py" in h.get("command", "") and sub in h.get("command", ""):
                        return False
            lst.append({"matcher": "Write|Edit|MultiEdit",
                        "hooks": [{"type": "command", "command": f'{py} "$CLAUDE_PROJECT_DIR/contexto/ctx.py" {sub}'}]})
            return True

        if garante("PreToolUse", "hook-guarda") | garante("PostToolUse", "hook-pos-edicao"):
            escrever(sp, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
            feito.append(".claude/settings.json (hooks: trava índices e características durante etapas; valida a cada MD salvo)")

    if not (raiz / ".git").exists() and a.git_init:
        subprocess.run(["git", "init", "-q"], cwd=raiz)
        feito.append("git init")
    if (raiz / ".git").is_dir():
        hook = raiz / ".git" / "hooks" / "pre-commit"
        if not hook.exists() or any(m in hook.read_text(encoding="utf-8", errors="ignore") for m in ("metodogalhos", "metodo-contexto")):
            if not hook.exists() or hook.read_text(encoding="utf-8", errors="ignore") != PRE_COMMIT:
                escrever(hook, PRE_COMMIT)
                try:
                    os.chmod(hook, 0o755)
                except OSError:
                    pass
                feito.append(".git/hooks/pre-commit (valida antes de cada commit)")
        else:
            avisos.append("já existe um .git/hooks/pre-commit; adicione nele: python contexto/ctx.py validar --hook-git || exit 1")
    elif not (raiz / ".git").exists():
        avisos.append("o projeto não está no git. O método usa o git para rastrear etapas: rode git init (ou instalar.py --git-init)")

    r = subprocess.run([sys.executable, str(destino), "indexar"], cwd=raiz, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print("Instalação do Método Galhos concluída.")
    for f in feito:
        print(f"- {f}")
    if not feito:
        print("- nada a atualizar: o kit já estava na versão atual")
    for x in avisos:
        print(f"Aviso: {x}")
    print(r.stdout.strip() or r.stderr.strip())


if __name__ == "__main__":
    main()
