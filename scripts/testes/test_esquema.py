r"""Confere que o recorte e os dois bancos falam a mesma língua.

  - As colunas de cada CSV (tcc\esquema.py) são as colunas das tabelas do
    bancos\postgresql\01_criar_tabelas.sql, na mesma ordem.
  - Os domínios do tcc\recorte\config.py são os das regras CHECK.
  - Cada COPY do bancos\duckdb\01_gerar_parquet.sql tem as colunas do
    PostgreSQL, na mesma ordem, com o tipo equivalente.
  - O bancos\duckdb\02_criar_views.sql lê os Parquet da pasta definida em
    tcc\caminhos.py (dados\parquet).
Se alguém mudar um lado e esquecer o outro, este teste falha antes da carga.
"""
import re
import unittest

import base_miniatura  # noqa: F401  (põe a pasta scripts no caminho de import)

from tcc import caminhos
from tcc.banco_duckdb import ler_sql_parquet, problemas_sql, problemas_views
from tcc.esquema import COLUNAS, TABELAS, TABELAS_CODIGOS, ler_tabelas_sql, rotulo_recorte, tipo_duckdb
from tcc.recorte import config


@unittest.skipUnless(caminhos.SQL_CRIAR_TABELAS.is_file(), f"não achei {caminhos.SQL_CRIAR_TABELAS}")
class TestEsquema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = caminhos.SQL_CRIAR_TABELAS.read_text(encoding="utf-8")
        cls.tabelas = ler_tabelas_sql(caminhos.SQL_CRIAR_TABELAS)

    def test_mesmas_tabelas(self):
        self.assertEqual(sorted(self.tabelas), sorted(COLUNAS))
        self.assertEqual(sorted(TABELAS), sorted(COLUNAS))

    def test_mesmas_colunas_na_mesma_ordem(self):
        for tabela, colunas in COLUNAS.items():
            self.assertEqual(list(self.tabelas[tabela]), colunas, tabela)

    def test_todo_tipo_tem_equivalente_no_duckdb(self):
        for tabela, colunas in self.tabelas.items():
            for coluna, tipo in colunas.items():
                self.assertIsNotNone(tipo_duckdb(tipo), f"{tabela}.{coluna}: {tipo}")

    def test_arquivos_de_codigos_sao_as_tabelas_de_codigos(self):
        self.assertEqual(tuple(config.ARQUIVOS_DE_CODIGOS.values()), TABELAS_CODIGOS)

    def test_dominios_das_regras_check(self):
        esperado = {
            "identificador_matriz_filial": config.MATRIZ_FILIAL,
            "situacao_cadastral": config.SITUACOES,
            "porte_empresa": config.PORTES,
            "identificador_socio": config.TIPOS_SOCIO,
        }
        achados = {coluna: tuple(int(v) for v in valores.split(","))
                   for coluna, valores in re.findall(r"CHECK \((\w+) IN \(([\d, ]+)\)\)", self.texto)}
        self.assertEqual(achados, esperado)
        entre = re.search(r"CHECK \(faixa_etaria BETWEEN (\d+) AND (\d+)\)", self.texto)
        self.assertEqual(range(int(entre.group(1)), int(entre.group(2)) + 1), config.FAIXAS_ETARIAS)

    @unittest.skipUnless(caminhos.SQL_GERAR_PARQUET.is_file(), f"não achei {caminhos.SQL_GERAR_PARQUET}")
    def test_sql_do_duckdb_confere_com_o_postgresql(self):
        preambulo, copias = ler_sql_parquet()
        self.assertEqual(problemas_sql(copias, self.tabelas), [])
        self.assertIn("SET memory_limit = '2GiB';", preambulo)
        self.assertIn("SET threads = 8;", preambulo)

    @unittest.skipUnless(caminhos.SQL_CRIAR_VIEWS.is_file(), f"não achei {caminhos.SQL_CRIAR_VIEWS}")
    def test_views_leem_a_pasta_dos_parquet(self):
        self.assertEqual(problemas_views(), [])


class TestCaminhos(unittest.TestCase):
    """As pastas dos dados e o rótulo das medições."""

    def test_pastas_do_recorte(self):
        self.assertEqual(caminhos.RECORTE, caminhos.PASTA_DADOS / "csv")
        self.assertEqual(caminhos.pasta_recorte("4781400", teste=True), caminhos.PASTA_DADOS / "csv_teste")
        self.assertEqual(caminhos.pasta_recorte("47"), caminhos.PASTA_DADOS / "csv_47")
        self.assertEqual(caminhos.PASTA_PARQUET, caminhos.PASTA_DADOS / "parquet")

    def test_rotulo_das_medicoes(self):
        self.assertEqual(rotulo_recorte({"cnae": ["4781400"], "limite": None}), "dados_4781400")
        self.assertEqual(rotulo_recorte({"cnae": ["47"], "limite": 200000}), "dados_47_teste")


if __name__ == "__main__":
    unittest.main()
