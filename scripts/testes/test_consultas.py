r"""Consultas do benchmark (etapas 5 e 6).

  - As consultas de consultas\ vão de C01 a C25, cada uma com cabeçalho, um
    único comando SQL e nada que o pgbench trate como variável.
  - Cada índice do 03_criar_indices.sql está numa coluna que existe, e o
    script apaga todos antes de criá-los, para poder rodar de novo.
  - O 00_configurar_servidor.sql e o 01_criar_tabelas.sql dão ao PostgreSQL a
    memória e o paralelismo do DuckDB, na construção e nas consultas, com valores
    que o PostgreSQL aceita no Windows.
  - Leitura do log do pgbench, normalização e soma de verificação dos resultados.
  - Medição e conferência de uma consulta com o ferramentas\duckdb.exe de
    verdade, num banco temporário (não toca no banco real).
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import base_miniatura  # noqa: F401  (põe a pasta scripts no caminho de import)

from tcc import caminhos
from tcc import consultas as cq
from tcc.erros import ErroTCC
from tcc.esquema import ler_tabelas_sql, sem_comentarios


@unittest.skipUnless(caminhos.PASTA_CONSULTAS.is_dir(), f"não achei {caminhos.PASTA_CONSULTAS}")
class TestArquivosDasConsultas(unittest.TestCase):
    def test_consultas_de_c01_a_c25(self):
        self.assertEqual([c.id for c in cq.ler_consultas()], [f"C{n:02d}" for n in range(1, 26)])

    def test_escolher_consultas(self):
        self.assertEqual([c.id for c in cq.ler_consultas(escolhidas=["C13", "C01"])], ["C01", "C13"])
        with self.assertRaises(ErroTCC):
            cq.ler_consultas(escolhidas=["C99"])

    def test_recusa_variavel_do_pgbench_e_dois_comandos(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "C01_a.sql").write_text("-- C01 Teste\nSELECT x::text FROM t;\n", encoding="utf-8")
            with self.assertRaises(ErroTCC):
                cq.ler_consultas(pasta)
            (pasta / "C01_a.sql").write_text("-- C01 Teste\nSELECT 1; SELECT 2;\n", encoding="utf-8")
            with self.assertRaises(ErroTCC):
                cq.ler_consultas(pasta)
            (pasta / "C01_a.sql").write_text("-- C01 Teste\nSELECT ':a' AS x;\n", encoding="utf-8")
            self.assertEqual(cq.ler_consultas(pasta)[0].sql, "SELECT ':a' AS x;")


@unittest.skipUnless(caminhos.SQL_CRIAR_INDICES.is_file(), f"não achei {caminhos.SQL_CRIAR_INDICES}")
class TestIndicesEConfiguracao(unittest.TestCase):
    def test_indices_em_colunas_que_existem(self):
        tabelas = ler_tabelas_sql(caminhos.SQL_CRIAR_TABELAS)
        indices = cq.indices_do_script()
        self.assertEqual(len(indices), 24)
        for nome, tabela, metodo, colunas in indices:
            self.assertIn(tabela, tabelas, nome)
            self.assertIn(metodo, ("btree", "gin"), nome)
            for coluna in colunas.split(","):
                self.assertIn(coluna.split()[0], tabelas[tabela], f"{nome}: {coluna}")

    def test_script_apaga_os_indices_antes_de_criar(self):
        texto = sem_comentarios(caminhos.SQL_CRIAR_INDICES.read_text(encoding="utf-8"))
        apagados = re.search(r"DROP INDEX IF EXISTS(.*?);", texto, re.S)[1]
        self.assertEqual(sorted(n.strip() for n in apagados.split(",")),
                         sorted(nome for nome, *_ in cq.indices_do_script()))

    def test_mesma_memoria_e_mesmo_paralelismo_do_duckdb(self):
        sistema, tabelas = cq.configuracao_esperada()
        self.assertEqual(sistema["shared_buffers"], "2GB")
        self.assertEqual(sistema["work_mem"], "256MB")
        self.assertEqual(sistema["maintenance_work_mem"], "2047MB")   # o máximo no Windows, 1 MB abaixo de 2 GB
        self.assertIn("SET memory_limit = '2GiB';", cq.PREAMBULO_DUCKDB)
        threads = int(re.search(r"SET threads = (\d+);", " ".join(cq.PREAMBULO_DUCKDB))[1])
        # o processo principal mais os auxiliares = as threads do DuckDB, nas consultas e nos índices
        self.assertEqual(int(sistema["max_parallel_workers_per_gather"]) + 1, threads)
        self.assertEqual(int(sistema["max_parallel_maintenance_workers"]) + 1, threads)
        self.assertGreaterEqual(int(sistema["max_parallel_workers"]), threads - 1)
        self.assertGreaterEqual(int(sistema["max_worker_processes"]), int(sistema["max_parallel_workers"]))
        self.assertEqual(tabelas, {t: threads - 1 for t in ("estabelecimento_empresarial",
                                                            "estabelecimento_cnae_secundaria", "socio",
                                                            "faz_parte")})

    def test_memoria_aceita_pelo_postgresql_no_windows(self):
        # No Windows, o long tem 4 bytes, e o PostgreSQL limita os parâmetros de memória
        # medidos em kB a INT_MAX / 1024 = 2.097.151 kB: '2GB' seria recusado.
        unidades = {"kB": 1, "MB": 1024, "GB": 1024 ** 2}
        sistema, _ = cq.configuracao_esperada()
        for nome in ("work_mem", "maintenance_work_mem"):
            valor, unidade = re.fullmatch(r"(\d+)(kB|MB|GB)", sistema[nome]).groups()
            self.assertLessEqual(int(valor) * unidades[unidade], 2 ** 31 // 1024 - 1, nome)

    def test_construcao_do_duckdb_com_a_configuracao_das_consultas(self):
        from tcc.banco_duckdb import ler_sql_parquet
        preambulo, _ = ler_sql_parquet()
        for comando in cq.PREAMBULO_DUCKDB:
            if comando.startswith(("SET memory_limit", "SET threads")):
                self.assertIn(comando, preambulo)


class TestLeituraENormalizacao(unittest.TestCase):
    def test_log_do_pgbench(self):
        log = "0 1 2500 0 1734000000 200\n0 0 1000 0 1734000000 100\n0 2 1500000 0 1734000001 0\n"
        self.assertEqual(cq.ler_log_pgbench(log), [0.001, 0.0025, 1.5])
        with self.assertRaises(ErroTCC):
            cq.ler_log_pgbench("0 0 failed 0 1734000000 100\n")

    def test_mesmo_valor_nos_dois_bancos(self):
        pares = [("t", "true"), ("f", "false"), ("1234.50", "1234.500"), ("2000", "2000.0"),
                 ("0.1", "0.10"), ("1e3", "1000"), ("SP", "SP"), (cq.NULO, cq.NULO)]
        for postgresql, duckdb in pares:
            self.assertEqual(cq.normalizar(postgresql), cq.normalizar(duckdb), postgresql)
        self.assertNotEqual(cq.normalizar(cq.NULO), cq.normalizar(""))
        self.assertNotEqual(cq.normalizar("1234.51"), cq.normalizar("1234.5"))

    def test_soma_de_verificacao_nao_depende_da_ordem(self):
        a = [["11111111", "0001", "t"], ["22222222", "0002", "f"]]
        b = [["22222222", "0002", "false"], ["11111111", "0001", "true"]]
        self.assertEqual(cq.digital(a), cq.digital(b))
        self.assertEqual(cq.digital(a)[0], 2)
        self.assertNotEqual(cq.digital(a), cq.digital(a + [a[0]]))   # uma linha repetida muda a soma

    def test_estatisticas(self):
        e = cq.estatisticas([0.4, 0.1, 0.3, 0.2])
        self.assertAlmostEqual(e["mediana"], 0.25)
        self.assertAlmostEqual(e["media"], 0.25)
        self.assertEqual((e["menor"], e["maior"]), (0.1, 0.4))
        self.assertAlmostEqual(e["desvio_padrao"], 0.129099, places=5)


@unittest.skipUnless(caminhos.DUCKDB_EXE.is_file(), f"não achei {caminhos.DUCKDB_EXE}")
class TestDuckDBDeVerdade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls.tmp.name)
        cls.banco = cls.raiz / "teste.duckdb"
        subprocess.run([str(caminhos.DUCKDB_EXE), str(cls.banco), "-bail", "-batch"], check=True,
                       input=b"CREATE TABLE t AS SELECT range AS x, range % 2 = 0 AS par, "
                             b"CAST(range AS DECIMAL(10,2)) / 4 AS d, NULL AS n FROM range(1000);\n")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def consulta(self, sql):
        return cq.Consulta("C01", "teste", self.raiz / "C01.sql", sql)

    def test_mede_cada_execucao(self):
        tempos = cq.medir_duckdb(self.consulta("SELECT count(*) FROM t;"), 3, raiz=self.raiz, banco=self.banco)
        self.assertEqual(len(tempos), 3)
        self.assertTrue(all(t >= 0 for t in tempos))

    def test_digital_do_resultado(self):
        linhas, _ = cq.digital_duckdb(self.consulta("SELECT x, par, d, n FROM t;"), raiz=self.raiz, banco=self.banco)
        self.assertEqual(linhas, 1000)
        esperado = cq.digital([[str(x), "t" if x % 2 == 0 else "f", f"{x / 4:.2f}", cq.NULO] for x in range(1000)])
        self.assertEqual(cq.digital_duckdb(self.consulta("SELECT x, par, d, n FROM t;"), raiz=self.raiz,
                                           banco=self.banco), esperado)

    def test_erro_de_sql_vira_erro_do_tcc(self):
        with self.assertRaises(ErroTCC):
            cq.medir_duckdb(self.consulta("SELECT nao_existe FROM t;"), 1, raiz=self.raiz, banco=self.banco)


if __name__ == "__main__":
    unittest.main()
