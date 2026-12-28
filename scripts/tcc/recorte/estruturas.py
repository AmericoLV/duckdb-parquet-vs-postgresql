"""Estruturas que economizam memória: o recorte guarda milhões de CNPJs.

Um set comum do Python com 6 milhões de CNPJs ocuparia centenas de MB; estas
estruturas ocupam uma fração disso, o que permite rodar a geração num
computador com pouca memória livre.
"""
from array import array
from bisect import bisect_left

from .conversao import iso


class ConjuntoCnpj:
    """Conjunto de CNPJs básicos: um bit por número possível de 8 dígitos
    (12,5 MB fixos, contra ~400 MB de um set do Python) e um set comum para os
    CNPJs alfanuméricos, que existem desde julho de 2026."""

    def __init__(self):
        self.bits = bytearray(12_500_000)
        self.alfa = set()
        self.total = 0

    def adicionar(self, cnpj):
        """Recebe bytes; devolve True se o CNPJ ainda não estava no conjunto."""
        if cnpj.isdigit():
            n = int(cnpj)
            posicao, bit = n >> 3, 1 << (n & 7)
            if self.bits[posicao] & bit:
                return False
            self.bits[posicao] |= bit
        else:
            if cnpj in self.alfa:
                return False
            self.alfa.add(cnpj)
        self.total += 1
        return True

    def __contains__(self, cnpj):
        if cnpj.isdigit():
            n = int(cnpj)
            return bool(self.bits[n >> 3] & (1 << (n & 7)))
        return cnpj in self.alfa

    def __len__(self):
        return self.total

    def numericos_ordenados(self):
        saida = array("I")
        for posicao, valor in enumerate(self.bits):
            if valor:
                base = posicao << 3
                for bit in range(8):
                    if valor & (1 << bit):
                        saida.append(base + bit)
        return saida


class DadosSimples:
    """SIMPLES/MEI (Observação C) das empresas do recorte, em arrays compactos
    (~21 bytes por empresa) indexados pela posição do CNPJ na lista ordenada."""

    OPCAO = {"S": 1, "N": 2}         # 0 = empresa sem registro no arquivo Simples
    TEXTO = ("", "true", "false", "")  # 3 = registro com opção vazia/inválida

    def __init__(self, selecionadas):
        self.ordenados = selecionadas.numericos_ordenados()
        n = len(self.ordenados)
        self.opcoes = bytearray(n)
        self.datas = array("I", bytes(16 * n))  # 4 datas por empresa
        self.alfa = {}

    def _posicao(self, cnpj):
        return bisect_left(self.ordenados, int(cnpj))

    def guardar(self, cnpj, opcao_simples, datas_simples, opcao_mei, datas_mei):
        """Devolve False se a empresa já tinha registro (duplicado: fica o primeiro)."""
        os_ = self.OPCAO.get(opcao_simples, 3)
        om = self.OPCAO.get(opcao_mei, 3)
        datas = (*datas_simples, *datas_mei)
        if not cnpj.isdigit():
            if cnpj in self.alfa:
                return False
            self.alfa[cnpj] = (os_, om, datas)
            return True
        i = self._posicao(cnpj)
        if self.opcoes[i]:
            return False
        self.opcoes[i] = os_ | (om << 2)
        self.datas[4 * i:4 * i + 4] = array("I", datas)
        return True

    def colunas(self, cnpj):
        """[opcao_simples, data_opcao, data_exclusao, opcao_mei, data_opcao, data_exclusao]"""
        if cnpj.isdigit():
            i = self._posicao(cnpj)
            codigo = self.opcoes[i]
            os_, om, datas = codigo & 3, codigo >> 2, self.datas[4 * i:4 * i + 4]
        else:
            os_, om, datas = self.alfa.get(cnpj, (0, 0, (0, 0, 0, 0)))
        return [self.TEXTO[os_], iso(datas[0]), iso(datas[1]),
                self.TEXTO[om], iso(datas[2]), iso(datas[3])]
