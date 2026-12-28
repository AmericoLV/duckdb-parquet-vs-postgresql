"""Filtro do recorte: quais CNAEs entram (como CNAE principal do estabelecimento)."""
from .erros import ErroRecorte


class FiltroCnae:
    """Códigos completos (4781400) ou prefixos (47 = divisão 47, 478 = grupo).

    Aceita a escrita oficial (4781-4/00) e vários códigos separados por vírgula."""

    def __init__(self, texto):
        self.prefixos = tuple(p.replace("-", "").replace("/", "").replace(".", "").strip()
                              for p in texto.split(","))
        if not all(p.isdecimal() and 1 <= len(p) <= 7 for p in self.prefixos):
            raise ErroRecorte(f"--cnae inválido: {texto!r} (use 4781400, 4781-4/00 ou um prefixo como 47)")
        # Com códigos completos dá para descartar a linha antes de separar os campos.
        completos = all(len(p) == 7 for p in self.prefixos)
        self.alvos = tuple(p.encode() for p in self.prefixos) if completos else None
        self.nome = "_".join(self.prefixos)

    def candidato(self, registro):
        return self.alvos is None or any(alvo in registro for alvo in self.alvos)
