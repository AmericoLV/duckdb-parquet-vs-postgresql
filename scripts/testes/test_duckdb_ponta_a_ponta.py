r"""Etapa 3 de ponta a ponta: o banco DuckDB/Parquet da base em miniatura.

Gera o recorte da base em miniatura e cria com ele um banco DuckDB numa pasta
temporária com a mesma estrutura da pasta do TCC (dados\csv, dados\parquet e
bancos\duckdb), com o ferramentas\duckdb.exe de verdade. Não toca no banco real.
"""
import tempfile
import unittest
from pathlib import Path

from base_miniatura import recorte_miniatura, silencio

from tcc import caminhos
from tcc.banco_duckdb import DuckDB, criar, criar_views
from tcc.erros import ErroTCC
from tcc.esquema import TABELAS, ler_contagens


@unittest.skipUnless(caminhos.DUCKDB_EXE.is_file(), f"não achei {caminhos.DUCKDB_EXE}")
class TestDuckDBPontaAPonta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls.tmp.name)
        cls.dados = recorte_miniatura(cls.raiz)
        cls.medicoes = cls.raiz / "medicoes"
        with silencio():
            cls.arquivo_medicoes = criar(cls.dados, cls.raiz, caminhos.DUCKDB_EXE, cls.medicoes)
        cls.duckdb = DuckDB(caminhos.DUCKDB_EXE, cls.raiz)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parquet(self, tabela):
        return self.duckdb.pasta_parquet / f"{tabela}.parquet"

    def test_parquet_em_dados_e_banco_em_bancos(self):
        self.assertEqual(self.duckdb.pasta_parquet, self.raiz / "dados" / "parquet")
        self.assertEqual(self.duckdb.banco, self.raiz / "bancos" / "duckdb" / "tcc_cnpj.duckdb")
        for tabela in TABELAS:
            self.assertTrue(self.parquet(tabela).is_file(), tabela)
        self.assertTrue(self.duckdb.banco.is_file())

    def test_views_leem_as_linhas_do_recorte(self):
        esperado = ler_contagens(self.dados)["tabelas"]
        linhas = {r["t"]: int(r["n"]) for r in self.duckdb.consulta(
            " UNION ALL ".join(f"SELECT '{t}' AS t, count(*) AS n FROM {t}" for t in TABELAS))}
        self.assertEqual(linhas, esperado)

    def test_valores_e_tipos(self):
        loja = self.duckdb.consulta("SELECT razao_social, capital_social, opcao_simples, data_opcao_simples, "
                                    "pais FROM estabelecimento_empresarial "
                                    "WHERE cnpj_basico = '11111111' AND cnpj_ordem = '0001'")[0]
        self.assertEqual(loja, {"razao_social": "LOJA A LTDA", "capital_social": "1000.50",
                                "opcao_simples": "true", "data_opcao_simples": "2020-01-01", "pais": "105"})
        secundarias = self.duckdb.consulta("SELECT codigo_cnae FROM estabelecimento_cnae_secundaria "
                                           "WHERE cnpj_basico = '11111111' AND cnpj_ordem = '0001' "
                                           "ORDER BY codigo_cnae")
        self.assertEqual([s["codigo_cnae"] for s in secundarias], ["4772500", "4782201"])
        tipos = {r["column_name"]: r["data_type"] for r in self.duckdb.consulta(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE (table_name = 'estabelecimento_empresarial' AND column_name = 'capital_social') "
            "OR (table_name = 'estabelecimento_cnae_secundaria' AND column_name = 'codigo_cnae')")}
        self.assertEqual(tipos, {"capital_social": "DECIMAL(20,2)", "codigo_cnae": "INTEGER"})

    def test_medicoes_gravadas(self):
        self.assertTrue(self.arquivo_medicoes.is_file())
        self.assertTrue(self.arquivo_medicoes.name.endswith("_dados_4781400.csv"), self.arquivo_medicoes.name)
        self.assertEqual(len(list(self.medicoes.glob("*_ambiente.txt"))), 1)
        cabecalho = self.arquivo_medicoes.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(cabecalho, "etapa,segundos,memoria_maxima_mb,cpu_segundos,lidos_mb,gravados_mb")

    def test_so_views_recria_sem_tocar_nos_parquet(self):
        antes = {t: self.parquet(t).stat().st_mtime_ns for t in TABELAS}
        linhas = criar_views(self.raiz, caminhos.DUCKDB_EXE)
        self.assertEqual(linhas, ler_contagens(self.dados)["tabelas"])
        self.assertEqual(antes, {t: self.parquet(t).stat().st_mtime_ns for t in TABELAS})

    def test_recusa_recorte_sem_contagens(self):
        with tempfile.TemporaryDirectory() as vazio:
            with self.assertRaises(ErroTCC):
                criar(Path(vazio), Path(vazio) / "tcc", caminhos.DUCKDB_EXE, Path(vazio) / "m")


if __name__ == "__main__":
    unittest.main()
