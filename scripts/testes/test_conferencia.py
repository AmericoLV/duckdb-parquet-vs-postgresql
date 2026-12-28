"""Testes das funções da conferência entre os bancos e do formato dos números."""
import unittest

import base_miniatura  # noqa: F401  (põe a pasta scripts no caminho de import)

from tcc.conferencia import iguais, impressao_digital, tabela_csv
from tcc.formato import numero


class TestIguais(unittest.TestCase):
    def test_booleanos_do_psql_e_do_duckdb(self):
        self.assertTrue(iguais("t", "true"))
        self.assertTrue(iguais("f", "false"))
        self.assertFalse(iguais("t", "false"))

    def test_numeros_com_grafias_diferentes(self):
        self.assertTrue(iguais("1.50", "1.5"))
        self.assertTrue(iguais("10", "10.00"))
        self.assertFalse(iguais("10", "11"))

    def test_textos_e_vazios(self):
        self.assertTrue(iguais("", ""))
        self.assertFalse(iguais("", "0"))
        self.assertFalse(iguais("abc", "ABC"))


class TestImpressaoDigital(unittest.TestCase):
    def test_um_resumo_por_tipo(self):
        sql = impressao_digital("t", {"n": "integer", "d": "date", "b": "boolean", "x": "text"})
        for trecho in ("count(*) AS linhas", "sum(n) AS soma_n", "min(d) AS min_d", "max(d) AS max_d",
                       "sum(d - DATE '1900-01-01') AS dias_d", "count(*) FILTER (WHERE b) AS verdadeiros_b",
                       "sum(length(x)) AS caracteres_x", "FROM t;"):
            self.assertIn(trecho, sql)

    def test_tabela_csv(self):
        self.assertEqual(tabela_csv("a,b\n1,2\n"), (["a", "b"], [["1", "2"]]))
        self.assertEqual(tabela_csv(""), ([], []))


class TestNumero(unittest.TestCase):
    def test_formato_brasileiro(self):
        self.assertEqual(numero(1234567), "1.234.567")
        self.assertEqual(numero(1234.56, 1), "1.234,6")
        self.assertEqual(numero(1576.4), "1.576")   # float sem casas decimais: arredondado


if __name__ == "__main__":
    unittest.main()
