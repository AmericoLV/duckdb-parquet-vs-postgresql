"""Números no formato brasileiro, para as mensagens e os arquivos de resultado."""


def numero(n, casas=0):
    """1234567 -> '1.234.567'   1234.5 com casas=1 -> '1.234,5'"""
    if casas == 0 and isinstance(n, int):
        return f"{n:,}".replace(",", ".")
    return f"{n:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
