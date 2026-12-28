r"""
TCC - Etapa 3: banco DuckDB/Parquet
===================================
"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_duckdb, caminhos  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ARQUIVO_CONTAGENS, TABELAS, ler_contagens  # noqa: E402
from tcc.formato import numero  # noqa: E402


def so_views(exe):
    linhas = banco_duckdb.criar_views(caminhos.RAIZ, exe)
    esperado = None
    if (caminhos.RECORTE / ARQUIVO_CONTAGENS).is_file():
        esperado = ler_contagens(caminhos.RECORTE)["tabelas"]
    print(f"Views recriadas em {caminhos.BANCO_DUCKDB}, lendo os Parquet de {caminhos.PASTA_PARQUET}")
    diferentes = []
    for t in TABELAS:
        situacao = "" if esperado is None else ("ok" if linhas[t] == esperado[t] else "DIFERENTE do recorte")
        if situacao.startswith("DIFERENTE"):
            diferentes.append(t)
        print(f"  {t:34} {numero(linhas[t]):>12}  {situacao}")
    if diferentes:
        raise ErroTCC("as linhas lidas pelas views não batem com o recorte: " + ", ".join(diferentes))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etapa 3: cria o banco DuckDB/Parquet com os CSVs do recorte.")
    ap.add_argument("--dados", type=Path, help=f"pasta dos CSVs (padrão: {caminhos.RECORTE})")
    ap.add_argument("--duckdb", type=Path, default=caminhos.DUCKDB_EXE, help="caminho do duckdb.exe")
    ap.add_argument("--sim", action="store_true", help="não pergunta antes de substituir os arquivos Parquet")
    ap.add_argument("--so-views", action="store_true", help="só recria as views, sem tocar nos Parquet")
    args = ap.parse_args(argv)

    try:
        if args.so_views:
            so_views(args.duckdb)
            return 0
        pasta = caminhos.pasta_de_dados(args.dados)
        ler_contagens(pasta)
        existentes = [t for t in TABELAS if (caminhos.PASTA_PARQUET / f"{t}.parquet").exists()]
        if existentes and not args.sim:
            resposta = input(f"{len(existentes)} arquivos Parquet já existem e serão substituídos. Continuar? (s/n) ")
            if resposta.strip().lower() not in ("s", "sim"):
                print("Cancelado; nada foi alterado.")
                return 0
        banco_duckdb.criar(pasta, caminhos.RAIZ, args.duckdb)
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
