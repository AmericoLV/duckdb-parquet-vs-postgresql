"""Consistência: tira os estabelecimentos cuja empresa não está no arquivo Empresas.

Sem a empresa, a linha de estabelecimento_empresarial ficaria sem razão social
e sem natureza jurídica. As CNAEs secundárias desses estabelecimentos saem
junto, porque apontam para eles (chave estrangeira). No recorte 4781-4/00 não
houve nenhum caso, mas a regra continua aqui para outros recortes e para os
testes com --limite.
"""
import csv


def _filtrar(caminho, encontradas):
    """Regrava o CSV só com as linhas cuja empresa (1ª coluna) está em `encontradas`.
    Devolve quantas linhas saíram."""
    temporario = caminho.with_suffix(".tmp")
    removidas = 0
    with open(caminho, encoding="utf-8", newline="") as entrada, \
            open(temporario, "w", encoding="utf-8", newline="", buffering=1 << 20) as saida:
        leitor, w = csv.reader(entrada), csv.writer(saida, lineterminator="\n")
        w.writerow(next(leitor))
        for linha in leitor:
            if linha[0].encode("latin-1") in encontradas:
                w.writerow(linha)
            else:
                removidas += 1
    temporario.replace(caminho)
    return removidas


def remover_orfaos(pasta, encontradas, estat):
    """Depois do passo 4: tira os estabelecimentos cuja empresa não está no arquivo
    Empresas, e as CNAEs secundárias deles."""
    removidas = _filtrar(pasta / "estabelecimento.csv", encontradas)
    cnaes = _filtrar(pasta / "estabelecimento_cnae_secundaria.csv", encontradas)
    estat["estabelecimento"] -= removidas
    estat["estabelecimento_sem_empresa_removidos"] = removidas
    estat["estabelecimento_cnae_secundaria"] -= cnaes
    estat["cnae_secundaria_removidas"] = cnaes
