r"""Etapas 2 e 4 de ponta a ponta, no PostgreSQL de verdade (teste opcional).

Cria o banco tcc_cnpj_teste com a base em miniatura, confere as linhas, cria o
banco DuckDB da mesma base numa pasta temporária (com a estrutura da pasta do
TCC), roda a conferência entre os dois e apaga o tcc_cnpj_teste no fim. Nunca
toca no tcc_cnpj. Se o tcc_cnpj_teste já existir antes do teste, o teste não roda.

Só roda quando pedido, porque precisa do servidor e da senha. No PowerShell,
dentro da pasta scripts:
    $env:TCC_TESTE_POSTGRESQL = "1"
    $env:PGPASSWORD = "<senha do postgres>"
    python -B -m unittest discover -s testes -p test_postgresql_ponta_a_ponta.py -v
"""
import os
import tempfile
import unittest
from pathlib import Path

from base_miniatura import recorte_miniatura, silencio

from tcc import caminhos
from tcc.banco_duckdb import DuckDB
from tcc.banco_duckdb import criar as criar_duckdb
from tcc.banco_postgresql import Psql, achar_psql, criar
from tcc.conferencia import conferir
from tcc.esquema import TABELAS, ler_contagens

BANCO_TESTE = "tcc_cnpj_teste"
assert BANCO_TESTE != caminhos.BANCO_POSTGRESQL


@unittest.skipUnless(os.environ.get("TCC_TESTE_POSTGRESQL") == "1", "teste opcional: defina TCC_TESTE_POSTGRESQL=1")
class TestPostgreSQLPontaAPonta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.psql = Psql(achar_psql())
        if cls.psql.banco_existe(BANCO_TESTE):
            raise unittest.SkipTest(f"o banco {BANCO_TESTE} já existe; o teste não mexe nele")
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        cls.dados = recorte_miniatura(raiz)
        cls.medicoes = raiz / "medicoes"
        try:
            with silencio():
                cls.arquivo_tempos = criar(cls.dados, cls.psql, BANCO_TESTE, cls.medicoes)
                criar_duckdb(cls.dados, raiz, caminhos.DUCKDB_EXE, raiz / "medicoes_duckdb")
                cls.iguais, cls.arquivo_conferencia = conferir(
                    cls.psql, DuckDB(caminhos.DUCKDB_EXE, raiz), BANCO_TESTE, raiz / "conferencia")
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        if cls.psql.banco_existe(BANCO_TESTE):
            cls.psql.sql("postgres", f"DROP DATABASE {BANCO_TESTE};")
        cls.tmp.cleanup()

    def test_linhas_de_cada_tabela(self):
        esperado = ler_contagens(self.dados)["tabelas"]
        for tabela in TABELAS:
            linhas = int(self.psql.sql(BANCO_TESTE, f"SELECT count(*) FROM {tabela};", "-tA").strip())
            self.assertEqual(linhas, esperado[tabela], tabela)

    def test_chaves_criadas(self):
        n = self.psql.sql(BANCO_TESTE, "SELECT count(*) FROM pg_constraint c "
                                       "JOIN pg_namespace n ON n.oid = c.connamespace "
                                       "WHERE n.nspname = 'public' AND c.contype IN ('p', 'f');", "-tA").strip()
        self.assertEqual(n, "21")   # 10 primárias + 11 estrangeiras

    def test_comentarios_com_acento(self):
        comentario = self.psql.sql(BANCO_TESTE, "SELECT col_description('socio'::regclass, 1);", "-tA").strip()
        self.assertEqual(comentario, "Número sequencial dado na geração do recorte (o mesmo no PostgreSQL e no DuckDB).")

    def test_tempos_gravados(self):
        linhas = self.arquivo_tempos.read_text(encoding="utf-8").splitlines()
        self.assertEqual(linhas[0], "etapa,segundos")
        self.assertTrue(linhas[-1].startswith("total,"))

    def test_conferencia_entre_os_bancos(self):
        self.assertTrue(self.iguais, self.arquivo_conferencia.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
