r"""
TCC - Etapa 5: preparar o PostgreSQL para as consultas
======================================================

Roda depois da etapa 2. Cria os índices das consultas do benchmark
(bancos\postgresql\03_criar_indices.sql), medindo o tempo e o tamanho de cada
um, e confere a configuração do servidor (00_configurar_servidor.sql): 2 GB de
memória e até 8 linhas de execução, como no DuckDB. Na sessão de medição
(medir_tcc.py), a configuração já vale desde a construção da base; fora dela,
este script a aplica. O tempo e o tamanho dos índices vão para
medicoes\postgresql (indices_...).

O shared_buffers só muda depois de reiniciar o serviço do PostgreSQL, o que
exige um PowerShell de administrador. O script avisa quando falta reiniciar.

O índice de trigramas do nome fantasia é o mais demorado.
"""
import argparse
import getpass
import sys
import time
from datetime import datetime

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_postgresql, caminhos  # noqa: E402
from tcc.consultas import (configuracao_postgresql, indices_do_script, problemas_do_servidor,  # noqa: E402
                           SERVICO_POSTGRESQL)
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ler_contagens, rotulo_recorte, sem_comentarios  # noqa: E402
from tcc.formato import numero  # noqa: E402
from tcc.medicao import MB, gravar_csv, memoria_livre_mb, nome_medicao  # noqa: E402


def comandos(caminho):
    """Os comandos de um script SQL, sem os comentários, na ordem."""
    return [c.strip() + ";" for c in sem_comentarios(caminho.read_text(encoding="utf-8")).split(";") if c.strip()]


def criar_indices(psql, banco):
    """Roda o 03_criar_indices.sql, um comando por vez, e devolve [(índice, tabela, método, colunas, s, bytes)]."""
    indices = {nome: (tabela, metodo, colunas) for nome, tabela, metodo, colunas in indices_do_script()}
    if psql.sql(banco, "SELECT count(*) FROM pg_available_extensions WHERE name = 'pg_trgm';", "-tA").strip() != "1":
        raise ErroTCC("a extensão pg_trgm (índice de trigramas) não está instalada neste PostgreSQL")
    medidos = []
    print(f"Índices das consultas ({caminhos.SQL_CRIAR_INDICES.name})")
    for comando in comandos(caminhos.SQL_CRIAR_INDICES):
        nome = comando.split()[2] if comando.upper().startswith("CREATE INDEX") else None
        if nome is None:                       # DROP INDEX e CREATE EXTENSION, fora do cronômetro
            psql.sql(banco, comando)
            continue
        print(f"  {nome} ...", end=" ", flush=True)
        inicio = time.perf_counter()
        psql.sql(banco, comando)
        segundos = time.perf_counter() - inicio
        tamanho = int(psql.sql(banco, f"SELECT pg_relation_size('{nome}');", "-tA").strip())
        medidos.append((nome, *indices[nome], segundos, tamanho))
        print(f"{segundos:.1f}s  {numero(tamanho / MB, 1)} MB", flush=True)
    return medidos


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etapa 5: cria os índices das consultas e configura o PostgreSQL.")
    ap.add_argument("--banco", default=caminhos.BANCO_POSTGRESQL)
    ap.add_argument("--usuario", default="postgres")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", type=int, default=5432)
    ap.add_argument("--psql", help="caminho do psql.exe (padrão: procura no PATH e em C:\\Program Files\\PostgreSQL)")
    args = ap.parse_args(argv)

    try:
        banco_postgresql.validar_nome_banco(args.banco)
        rotulo = rotulo_recorte(ler_contagens(caminhos.RECORTE))
        senha = None if banco_postgresql.senha_no_ambiente() else \
            getpass.getpass(f"Senha do usuário {args.usuario} no PostgreSQL: ")
        psql = banco_postgresql.Psql(banco_postgresql.achar_psql(args.psql), args.host, args.porta,
                                     args.usuario, senha)
        if not psql.banco_existe(args.banco):
            raise ErroTCC(f"o banco {args.banco} não existe. Rode o 2_criar_banco_postgresql.py antes.")
        inicio = datetime.now()
        livre = memoria_livre_mb()
        medidos = criar_indices(psql, args.banco)
        total_s = sum(m[4] for m in medidos)
        total_b = sum(m[5] for m in medidos)
        arquivo = nome_medicao(caminhos.MEDICOES_POSTGRESQL, "indices", inicio, rotulo).with_suffix(".csv")
        gravar_csv(arquivo, ["indice", "tabela", "metodo", "colunas", "segundos", "tamanho_bytes"],
                   [*([n, t, m, c, f"{s:.2f}", b] for n, t, m, c, s, b in medidos),
                    ["total", "", "", "", f"{total_s:.2f}", total_b]])
        tamanho_banco = psql.sql(args.banco, "SELECT pg_database_size(current_database());", "-tA").strip()
        print(f"\n{len(medidos)} índices em {total_s / 60:.1f} min, {numero(total_b / MB, 1)} MB; "
              f"banco com {numero(int(tamanho_banco) / MB, 1)} MB"
              + ("" if livre is None else f"; memória livre no início: {numero(livre)} MB"))
        print(f"Tempos e tamanhos gravados em {arquivo}")

        print(f"\nConfiguração do servidor ({caminhos.SQL_CONFIGURAR_SERVIDOR.name})")
        psql.script(args.banco, caminhos.SQL_CONFIGURAR_SERVIDOR)   # não muda nada se já estiver valendo
        mostrados, problemas = configuracao_postgresql(psql, args.banco)
        for nome in ("shared_buffers", "work_mem", "maintenance_work_mem", "max_parallel_workers_per_gather",
                     "max_parallel_maintenance_workers", "max_parallel_workers", "max_worker_processes",
                     "ordenacao_do_banco"):
            print(f"  {nome} = {mostrados[nome]}")
        if problemas:
            _, do_servidor = problemas_do_servidor(psql, args.banco)
            if len(do_servidor) < len(problemas):   # problema que um reinício não resolve
                raise ErroTCC("o PostgreSQL não está pronto para as consultas:\n  " + "\n  ".join(problemas))
            print("\nFALTA REINICIAR O POSTGRESQL para a configuração valer:\n  " + "\n  ".join(problemas))
            print(f"Num PowerShell aberto como administrador: Restart-Service {SERVICO_POSTGRESQL}")
            return 2
        print("PostgreSQL pronto para as consultas.")
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
