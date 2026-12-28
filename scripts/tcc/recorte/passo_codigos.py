"""Tabelas de códigos: natureza jurídica, qualificação, país, município, CNAE e motivo.

Entram completas. Um código usado nos dados mas ausente da tabela da Receita
(ex.: motivo 32) entra com a descrição SEM_DESCRICAO; sem isso, o banco
recusaria as chaves estrangeiras.
"""
from ..esquema import COLUNAS
from .config import ARQUIVOS_DE_CODIGOS, SEM_DESCRICAO
from .leitura import abrir_csv, membros, registros, separar
from .saida import escritor


def ler_tabelas_codigos(zip_externo, rel):
    """{tabela: {código: descrição}} das 6 tabelas de códigos da Receita."""
    tabelas = {}
    for arquivo, tabela in ARQUIVOS_DE_CODIGOS.items():
        codigos = {}
        with abrir_csv(zip_externo, membros(zip_externo, arquivo)[0]) as f:
            for registro in registros(f, rel, arquivo):
                campos = separar(registro, 2, rel, arquivo)
                if campos is None:
                    continue
                codigo = campos[0].strip()
                if not codigo.isdecimal():
                    rel.conta(arquivo, "código não numérico descartado")
                    rel.exemplo(arquivo, "código não numérico descartado", codigo)
                elif str(int(codigo)) in codigos:
                    rel.conta(arquivo, "código repetido descartado (ficou o primeiro)")
                    rel.exemplo(arquivo, "código repetido descartado (ficou o primeiro)", codigo)
                else:
                    codigos[str(int(codigo))] = campos[1]
        tabelas[tabela] = codigos
    return tabelas


def gravar_tabelas_codigos(tabelas, uso, pasta, estat):
    """Grava as tabelas de códigos completas, mais os códigos usados que faltam nelas.

    Devolve {tabela: [(código, linhas que o usam), ...]} dos códigos que faltavam."""
    faltantes = {}
    for tabela, codigos in tabelas.items():
        usados = uso[tabela]
        sem_descricao = [c for c in usados if c not in codigos]
        todos = dict(codigos)
        todos.update((c, SEM_DESCRICAO) for c in sem_descricao)
        with escritor(pasta / f"{tabela}.csv", COLUNAS[tabela]) as w:
            for codigo in sorted(todos, key=int):
                w.writerow([codigo, todos[codigo]])
        estat[tabela] = len(todos)
        if sem_descricao:
            faltantes[tabela] = sorted(((c, usados[c]) for c in sem_descricao), key=lambda par: int(par[0]))
    return faltantes
