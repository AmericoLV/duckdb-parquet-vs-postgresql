"""Testes das conversões de valores e do filtro de CNAE.

Rodar, dentro da pasta scripts:  python -B -m unittest discover -s testes -v
"""
import unittest
from collections import Counter

import base_miniatura  # noqa: F401  (põe a pasta scripts no caminho de import)

from tcc.recorte.conversao import conversor_capital, conversor_codigo, iso, ler_data
from tcc.recorte.erros import ErroRecorte
from tcc.recorte.filtro import FiltroCnae
from tcc.recorte.relatorio import Relatorio


class TestDatas(unittest.TestCase):
    def test_data_valida(self):
        self.assertEqual(ler_data("20200131"), (20200131, "2020-01-31"))

    def test_vazias_viram_nulo(self):
        for texto in ("", "0", "00000000", "  "):
            self.assertEqual(ler_data(texto), (0, ""), texto)

    def test_impossiveis_viram_nulo(self):
        for texto in ("20230231", "20231301", "2023", "abc"):
            self.assertEqual(ler_data(texto), (-1, ""), texto)

    def test_iso(self):
        self.assertEqual(iso(20070701), "2007-07-01")
        self.assertEqual(iso(0), "")


class TestCodigos(unittest.TestCase):
    def setUp(self):
        self.rel = Relatorio()

    def test_zeros_a_esquerda(self):
        self.assertEqual(conversor_codigo(self.rel, "X", "coluna")("0049"), "49")

    def test_vazio_vira_nulo_ou_zero(self):
        self.assertEqual(conversor_codigo(self.rel, "X", "coluna")(""), "")
        self.assertEqual(conversor_codigo(self.rel, "X", "coluna", obrigatorio=True)(""), "0")

    def test_fora_da_regra_check(self):
        porte = conversor_codigo(self.rel, "Empresas", "porte_empresa", permitidos=(0, 1, 3, 5))
        self.assertEqual(porte("03"), "3")
        self.assertEqual(porte("07"), "")
        self.assertEqual(self.rel.ocorrencias[("Empresas", "valor fora do domínio virou nulo: porte_empresa")], 1)

    def test_maior_que_o_tipo(self):
        self.assertEqual(conversor_codigo(self.rel, "X", "coluna")("40000"), "")  # smallint vai até 32767

    def test_uso_conta_os_codigos(self):
        uso = Counter()
        converter = conversor_codigo(self.rel, "X", "coluna", uso=uso)
        for texto in ("32", "032", ""):
            converter(texto)
        self.assertEqual(uso, Counter({"32": 2}))


class TestCapital(unittest.TestCase):
    def test_formatos(self):
        converter = conversor_capital(Relatorio(), "Empresas")
        self.assertEqual(converter("1000,50"), "1000.50")
        self.assertEqual(converter("1.000,50"), "1000.50")
        self.assertEqual(converter("0,00"), "0.00")
        self.assertEqual(converter(""), "")
        self.assertEqual(converter("abc"), "")


class TestFiltro(unittest.TestCase):
    def test_escrita_oficial(self):
        self.assertEqual(FiltroCnae("4781-4/00").prefixos, ("4781400",))

    def test_prefixo_nao_usa_descarte_rapido(self):
        self.assertIsNone(FiltroCnae("47").alvos)

    def test_varios_codigos(self):
        self.assertEqual(FiltroCnae("4781400,4782201").nome, "4781400_4782201")

    def test_invalido(self):
        with self.assertRaises(ErroRecorte):
            FiltroCnae("abc")


if __name__ == "__main__":
    unittest.main()
