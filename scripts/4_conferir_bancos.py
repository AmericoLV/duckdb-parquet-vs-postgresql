r"""
TCC - Etapa 4: conferência entre os dois bancos
===============================================

Confere que o banco PostgreSQL (tcc_cnpj) e o banco DuckDB/Parquet
(bancos\duckdb\tcc_cnpj.duckdb, que lê dados\parquet) guardam os mesmos dados:
em cada tabela, a mesma consulta resume cada coluna nos dois bancos e os resumos
são comparados. Os detalhes estão em tcc\conferencia.py e o resultado vai para
medicoes\conferencia.

Leva cerca de 8 segundos com o recorte 4781-4/00.
"""
import argparse
import getpass
import sys

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_duckdb, banco_postgresql, caminhos, conferencia  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etapa 4: confere que os dois bancos têm os mesmos dados.")
    ap.add_argument("--banco", default=caminhos.BANCO_POSTGRESQL, help="banco do PostgreSQL")
    ap.add_argument("--usuario", default="postgres")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", type=int, default=5432)
    ap.add_argument("--psql", help="caminho do psql.exe (padrão: procura no PATH e em C:\\Program Files\\PostgreSQL)")
    ap.add_argument("--threads", type=int,
                    help="limita as threads do DuckDB nesta conferência, para usar menos memória "
                         "(padrão: todas). A conferência não mede desempenho, então isso não muda o resultado")
    args = ap.parse_args(argv)

    try:
        banco_postgresql.validar_nome_banco(args.banco)
        if not caminhos.BANCO_DUCKDB.is_file():
            raise ErroTCC(f"não achei o banco DuckDB em {caminhos.BANCO_DUCKDB}. Rode o 3_criar_banco_duckdb.py antes.")
        senha = None if banco_postgresql.senha_no_ambiente() else \
            getpass.getpass(f"Senha do usuário {args.usuario} no PostgreSQL: ")
        psql = banco_postgresql.Psql(banco_postgresql.achar_psql(args.psql), args.host, args.porta,
                                     args.usuario, senha)
        preambulo, _ = banco_duckdb.ler_sql_parquet()   # mesmos SET da geração (teto de memória de 2 GB)
        if args.threads:
            preambulo.append(f"SET threads = {int(args.threads)};")
        duckdb = banco_duckdb.DuckDB(caminhos.DUCKDB_EXE, caminhos.RAIZ, preambulo)
        tudo_igual, _ = conferencia.conferir(psql, duckdb, args.banco)
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0 if tudo_igual else 1


if __name__ == "__main__":
    sys.exit(main())
