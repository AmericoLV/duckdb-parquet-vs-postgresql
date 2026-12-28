r"""Onde fica cada coisa do TCC. Nenhum outro arquivo monta caminhos de pasta.

Todos os caminhos partem da pasta do TCC (a pasta acima de scripts\). Por isso
os scripts rodam a partir de qualquer pasta e continuam funcionando se a pasta
TCC for movida ou renomeada. Para mudar uma pasta de lugar, mude aqui e rode os
testes. A pasta dos Parquet aparece também nos dois scripts SQL do DuckDB; o
testes\test_esquema.py avisa se eles não acompanharem.
"""
from pathlib import Path

from .erros import ErroTCC

RAIZ = Path(__file__).resolve().parents[2]          # ...\TCC

# dados\: os dados, um formato por pasta, na ordem em que são produzidos:
#   origem\ (o zip da Receita) -> csv\ (o recorte, etapa 1) -> parquet\ (etapa 3)
PASTA_DADOS = RAIZ / "dados"
ZIP_RECEITA = PASTA_DADOS / "origem" / "Base de Dados.zip"   # original da Receita: nunca é alterado
CNAE_DO_RECORTE = "4781400"                                    # 4781-4/00, o recorte usado nos bancos
PASTA_PARQUET = PASTA_DADOS / "parquet"                        # um Parquet por tabela, lido pelo DuckDB


def pasta_recorte(nome, teste=False):
    """Pasta dos CSVs de um recorte: dados\\csv para o CNAE do TCC (4781400) e
    dados\\csv_<cnae> para outro CNAE. Um teste com --limite ganha _teste no fim."""
    pasta = "csv" if nome == CNAE_DO_RECORTE else f"csv_{nome}"
    return PASTA_DADOS / (pasta + ("_teste" if teste else ""))


RECORTE = pasta_recorte(CNAE_DO_RECORTE)                       # dados\csv

# bancos\: os dois bancos. O PostgreSQL guarda os dados no próprio servidor;
# aqui ficam só os scripts que configuram o servidor e criam as tabelas.
PASTA_POSTGRESQL = RAIZ / "bancos" / "postgresql"
SQL_CONFIGURAR_SERVIDOR = PASTA_POSTGRESQL / "00_configurar_servidor.sql"   # memória e paralelismo da sessão
SQL_CRIAR_TABELAS = PASTA_POSTGRESQL / "01_criar_tabelas.sql"
SQL_CRIAR_CHAVES = PASTA_POSTGRESQL / "02_criar_chaves.sql"
BANCO_POSTGRESQL = "tcc_cnpj"

# O banco DuckDB tem duas partes: os dados, em dados\parquet, e o
# bancos\duckdb\tcc_cnpj.duckdb, que guarda só uma view por tabela. As views
# leem dados/parquet/<tabela>.parquet, um caminho relativo à pasta do TCC, então
# o DuckDB sempre roda com a pasta do TCC como pasta atual.
PASTA_DUCKDB = RAIZ / "bancos" / "duckdb"
SQL_GERAR_PARQUET = PASTA_DUCKDB / "01_gerar_parquet.sql"
SQL_CRIAR_VIEWS = PASTA_DUCKDB / "02_criar_views.sql"
BANCO_DUCKDB = PASTA_DUCKDB / "tcc_cnpj.duckdb"

# Consultas do benchmark (etapas 5 e 6): um .sql por consulta, o mesmo texto nos
# dois bancos, e o script dos índices que o PostgreSQL usa nelas.
PASTA_CONSULTAS = RAIZ / "consultas"
SQL_CRIAR_INDICES = PASTA_POSTGRESQL / "03_criar_indices.sql"

# ferramentas\
DUCKDB_EXE = RAIZ / "ferramentas" / "duckdb.exe"
RAMMAP_EXE = RAIZ / "ferramentas" / "RAMMap64.exe"      # esvazia o cache do Windows nas medições a frio

# medicoes\: uma pasta por etapa. Cada execução grava arquivos novos, com a data
# e a hora no nome, sem apagar os anteriores.
MEDICOES_POSTGRESQL = RAIZ / "medicoes" / "postgresql"
MEDICOES_DUCKDB = RAIZ / "medicoes" / "duckdb"
MEDICOES_CONFERENCIA = RAIZ / "medicoes" / "conferencia"
MEDICOES_CONSULTAS = RAIZ / "medicoes" / "consultas"
MEDICOES_CONSTRUCAO = RAIZ / "medicoes" / "construcao"   # índice das construções da sessão de medição


def pasta_de_dados(indicada=None):
    """Pasta dos CSVs do recorte: a do --dados (relativa à pasta atual ou à do TCC)
    ou, por padrão, dados\\csv."""
    if indicada is None:
        return RECORTE
    for pasta in (Path(indicada), Path.cwd() / indicada, RAIZ / indicada):
        if pasta.is_dir():
            return pasta.resolve()
    raise ErroTCC(f"não achei a pasta de dados {indicada}")
