r"""
TCC - Etapa 2: banco PostgreSQL
===============================

Cria o banco tcc_cnpj no PostgreSQL com os CSVs do recorte (dados\csv),
usando os scripts de bancos\postgresql. Os passos estão em tcc\banco_postgresql.py:
cria o banco com a ordenação C (se não existir ou se tiver outra ordenação),
APAGA e recria as 10 tabelas, carrega os CSVs, cria as chaves, gera as
estatísticas e confere as linhas de cada tabela. O tempo de cada passo vai para
medicoes\postgresql.

Nas medições do TCC, esta etapa roda dentro da sessão de medição (medir_tcc.py),
que antes aplica ao servidor a configuração do 00_configurar_servidor.sql.

"""
import argparse
import getpass
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_postgresql, caminhos  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ler_contagens  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etapa 2: cria o banco PostgreSQL com os CSVs do recorte.")
    ap.add_argument("--dados", type=Path, help=f"pasta dos CSVs (padrão: {caminhos.RECORTE})")
    ap.add_argument("--banco", default=caminhos.BANCO_POSTGRESQL)
    ap.add_argument("--usuario", default="postgres")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", type=int, default=5432)
    ap.add_argument("--psql", help="caminho do psql.exe (padrão: procura no PATH e em C:\\Program Files\\PostgreSQL)")
    ap.add_argument("--sim", action="store_true", help="não pergunta antes de apagar as tabelas de um banco existente")
    args = ap.parse_args(argv)

    try:
        banco_postgresql.validar_nome_banco(args.banco)
        pasta = caminhos.pasta_de_dados(args.dados)
        ler_contagens(pasta)   # confere o recorte antes de pedir a senha
        senha = None if banco_postgresql.senha_no_ambiente() else \
            getpass.getpass(f"Senha do usuário {args.usuario} no PostgreSQL: ")
        psql = banco_postgresql.Psql(banco_postgresql.achar_psql(args.psql), args.host, args.porta,
                                     args.usuario, senha)
        ordenacao = psql.ordenacao_do_banco(args.banco)
        if ordenacao is not None and not args.sim:
            aviso = ("as 10 tabelas dele serão APAGADAS e recriadas" if ordenacao == banco_postgresql.ORDENACAO else
                     f"ele tem a ordenação {ordenacao} e será APAGADO e recriado com a ordenação "
                     f"{banco_postgresql.ORDENACAO}, com as 10 tabelas carregadas de novo")
            resposta = input(f"O banco {args.banco} já existe: {aviso}. Continuar? (s/n) ")
            if resposta.strip().lower() not in ("s", "sim"):
                print("Cancelado; nada foi alterado.")
                return 0
        banco_postgresql.criar(pasta, psql, args.banco)
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
