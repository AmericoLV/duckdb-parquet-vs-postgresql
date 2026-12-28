"""Erro que interrompe a geração do recorte."""
from ..erros import ErroTCC


class ErroRecorte(ErroTCC):
    """Problema que impede a geração do recorte (arquivo faltando, cabeçalho errado...).

    É um ErroTCC: os módulos levantam este erro em vez de encerrar o programa,
    e o script 1_gerar_recorte.py mostra a mensagem e sai com código 1. Assim
    cada parte pode ser testada sozinha."""
