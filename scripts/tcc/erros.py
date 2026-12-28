"""O erro que interrompe uma etapa do TCC."""


class ErroTCC(Exception):
    """Problema que impede uma etapa: arquivo faltando, banco recusou um comando...

    A biblioteca levanta este erro em vez de encerrar o programa. Quem decide o
    que fazer é o script da etapa (scripts\\1_... a 4_...), que mostra a mensagem
    e sai com código 1. Assim cada parte pode ser testada sozinha."""
