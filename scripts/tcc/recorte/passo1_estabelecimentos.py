"""Passo 1: estabelecimentos com o CNAE como principal.

Grava estabelecimento.csv (intermediário) e estabelecimento_cnae_secundaria.csv
(Observação B), já no formato final: uma linha para cada CNAE secundária de cada
estabelecimento, na ordem da Receita, cada código uma vez só por estabelecimento.
Devolve o conjunto de empresas (cnpj_basico) do recorte. O estabelecimento que
tem o CNAE só como secundária fica de fora (é contado no relatório).

País: no estabelecimento do Brasil com o país vazio, entra o 105 (Brasil); o
estabelecimento no exterior sem país continua nulo (config.PAIS_BRASIL,
UF_EXTERIOR e MUNICIPIO_EXTERIOR).
"""
import time

from ..esquema import COLUNAS, COLUNAS_ETAPA
from .config import (INTEGER_MAX, MATRIZ_FILIAL, MUNICIPIO_EXTERIOR, NOME_SITUACAO, PAIS_BRASIL, SITUACOES,
                     UF_EXTERIOR)
from .conversao import conversor_codigo, conversor_data
from .estruturas import ConjuntoCnpj
from .leitura import abrir_csv, membros, registros, separar
from .saida import escritor, mostrar


def passo_estabelecimentos(zip_externo, filtro, pasta, rel, uso, estat, limite):
    """Passo 1: grava os estabelecimentos do recorte e as CNAEs secundárias de cada um."""
    origem = "Estabelecimentos"
    selecionadas = ConjuntoCnpj()
    matriz = conversor_codigo(rel, origem, "identificador_matriz_filial", permitidos=MATRIZ_FILIAL)
    situacao = conversor_codigo(rel, origem, "situacao_cadastral", permitidos=SITUACOES)
    motivo = conversor_codigo(rel, origem, "motivo_situacao_cadastral", obrigatorio=True,
                              uso=uso["motivo_situacao_cadastral"])
    pais = conversor_codigo(rel, origem, "pais", uso=uso["pais"])
    principal = conversor_codigo(rel, origem, "cnae_fiscal_principal", obrigatorio=True,
                                 maximo=INTEGER_MAX, uso=uso["atividade_economica"])
    secundaria = conversor_codigo(rel, origem, "cnae_fiscal_secundaria", maximo=INTEGER_MAX,
                                  uso=uso["atividade_economica"])
    municipio = conversor_codigo(rel, origem, "municipio", obrigatorio=True, uso=uso["municipio"])
    d_situacao = conversor_data(rel, origem, "data_situacao_cadastral")
    d_inicio = conversor_data(rel, origem, "data_inicio_atividade")
    d_especial = conversor_data(rel, origem, "data_situacao_especial")
    prefixos = filtro.prefixos
    alvos = filtro.alvos
    unico = alvos[0] if alvos is not None and len(alvos) == 1 else None
    pais_brasil = 0   # estabelecimentos do Brasil com o país vazio que receberam o 105

    with escritor(pasta / "estabelecimento.csv", COLUNAS_ETAPA["estabelecimento"]) as w_est, \
            escritor(pasta / "estabelecimento_cnae_secundaria.csv",
                     COLUNAS["estabelecimento_cnae_secundaria"]) as w_cnae:
        for info in membros(zip_externo, origem):
            inicio, lidos, gravados = time.perf_counter(), 0, 0
            with abrir_csv(zip_externo, info) as f:
                for registro in registros(f, rel, origem, limite):
                    lidos += 1
                    # descarte rápido, antes de separar os campos (91% das linhas)
                    if unico is not None:
                        if unico not in registro:
                            continue
                    elif not filtro.candidato(registro):
                        continue
                    c = separar(registro, 30, rel, origem)
                    if c is None:
                        continue
                    secundarias = [s.strip() for s in c[12].split(",") if s.strip()]
                    if not c[11].strip().startswith(prefixos):
                        if any(s.startswith(prefixos) for s in secundarias):
                            estat["fora_so_como_secundaria"] += 1   # CNAE só como secundária: fica de fora
                        continue  # ou o código apareceu em outro campo (telefone, CEP...)
                    if len(c[0]) != 8 or len(c[1]) != 4 or len(c[2]) != 2:
                        rel.conta(origem, "CNPJ com tamanho errado descartado")
                        rel.exemplo(origem, "CNPJ com tamanho errado descartado", "".join(c[:3]))
                        continue
                    cep, uf = c[18], c[19]
                    if len(cep) > 8 or len(uf) > 2:
                        rel.conta(origem, "CEP ou UF maior que o tamanho da coluna virou nulo")
                        cep, uf = (cep if len(cep) <= 8 else ""), (uf if len(uf) <= 2 else "")
                    sit = situacao(c[5])
                    cod_municipio = municipio(c[20])
                    pais_estab = pais(c[9])
                    if not c[9].strip() and uf != UF_EXTERIOR and cod_municipio != MUNICIPIO_EXTERIOR:
                        pais_estab = PAIS_BRASIL
                        pais_brasil += 1
                    lista = []
                    for s in secundarias:
                        codigo = secundaria(s)
                        if not codigo:
                            continue
                        if codigo in lista:
                            rel.conta(origem, "CNAE secundária repetida no mesmo estabelecimento (entrou uma vez)")
                            continue
                        lista.append(codigo)
                    w_est.writerow([
                        c[0], c[1], c[2], matriz(c[3]), c[4], sit, d_situacao(c[6]), motivo(c[7]),
                        c[8], pais_estab, d_inicio(c[10]), principal(c[11]), c[13], c[14],
                        c[15], c[16], c[17], cep, uf, cod_municipio, c[21], c[22], c[23], c[24], c[25],
                        c[26], c[27], c[28], d_especial(c[29]),
                    ])
                    for codigo in lista:   # Observação B: uma linha por CNAE secundária
                        w_cnae.writerow((c[0], c[1], codigo))
                    estat["estabelecimento_cnae_secundaria"] += len(lista)
                    estat["cnaes_secundarias"] += len(lista)
                    estat["com_cnae_secundaria"] += bool(lista)
                    estat["situacao_" + NOME_SITUACAO.get(sit, "fora do domínio")] += 1
                    selecionadas.adicionar(c[0].encode("latin-1"))
                    gravados += 1
            estat["estabelecimentos_lidos"] += lidos
            estat["estabelecimento"] += gravados
            mostrar(origem, info, lidos, gravados, inicio)
    if pais_brasil:
        rel.conta(origem, f"país vazio em estabelecimento do Brasil virou {PAIS_BRASIL} (BRASIL)", pais_brasil)
        uso["pais"][PAIS_BRASIL] += pais_brasil   # o 105 precisa existir na tabela pais (chave estrangeira)
    return selecionadas
