"""Conversão dos valores da Receita para o formato dos CSVs.

  datas ............ AAAAMMDD -> AAAA-MM-DD; "00000000", vazio e data impossível -> nulo
  códigos .......... "0049" -> "49"; vazio -> nulo (ou 0, se a coluna é NOT NULL);
                     fora da regra CHECK ou grande demais para o tipo -> nulo (ou 0)
  capital social ... "1000,50" -> "1000.50"

Os conversores usam cache: datas e códigos se repetem milhões de vezes. Cada
valor tratado é contado no relatório (rel.conta).
"""
import re
from datetime import date

from .config import SMALLINT_MAX

_DATAS = {}  # texto da Receita -> (AAAAMMDD como int: >0 válida, 0 vazia, -1 impossível; 'AAAA-MM-DD')


def ler_data(s):
    r = _DATAS.get(s)
    if r is None:
        r = (0, "")
        if s.isdecimal() and len(s) == 8 and s != "00000000":
            try:
                date(int(s[:4]), int(s[4:6]), int(s[6:]))
                r = (int(s), f"{s[:4]}-{s[4:6]}-{s[6:]}")
            except ValueError:
                r = (-1, "")
        elif s.strip() not in ("", "0", "00000000"):
            r = (-1, "")
        _DATAS[s] = r
    return r


def iso(aaaammdd):
    """20070701 -> '2007-07-01'; 0 -> '' (nulo)."""
    if not aaaammdd:
        return ""
    s = f"{aaaammdd:08d}"
    return f"{s[:4]}-{s[4:6]}-{s[6:]}"


def conversor_data(rel, origem, coluna):
    def converter(s):
        valor, texto = ler_data(s)
        if valor < 0:
            rel.conta(origem, f"data impossível virou nulo: {coluna}")
            rel.exemplo(origem, f"data impossível virou nulo: {coluna}", s)
        return texto
    return converter


def conversor_codigo(rel, origem, coluna, obrigatorio=False, permitidos=None, maximo=SMALLINT_MAX, uso=None):
    """Código numérico da Receita -> inteiro em texto ('0049' -> '49').

    Vazio vira nulo, ou 0 se a coluna é NOT NULL. Valor não numérico, grande
    demais para o tipo ou fora da regra CHECK também vira nulo (ou 0).
    `uso` (Counter) registra os códigos usados, para conferir a tabela de códigos.
    """
    cache = {}
    vazio = "0" if obrigatorio else ""
    descricao = f"valor fora do domínio virou {'0' if obrigatorio else 'nulo'}: {coluna}"

    def converter(s):
        r = cache.get(s)
        if r is None:
            if not s.strip():
                r = (vazio, False)
            elif s.isdecimal() and int(s) <= maximo and (permitidos is None or int(s) in permitidos):
                r = (str(int(s)), False)
            else:
                r = (vazio, True)
            cache[s] = r
        if r[1]:
            rel.conta(origem, descricao)
            rel.exemplo(origem, descricao, s)
        if uso is not None and r[0]:
            uso[r[0]] += 1
        return r[0]
    return converter


_CAPITAL = re.compile(r"\d{1,18}(\.\d{1,2})?")


def conversor_capital(rel, origem):
    def converter(s):
        if not s:
            return ""
        valor = s.replace(".", "").replace(",", ".")
        if _CAPITAL.fullmatch(valor):
            return valor
        rel.conta(origem, "capital social inválido virou nulo")
        rel.exemplo(origem, "capital social inválido virou nulo", s)
        return ""
    return converter
