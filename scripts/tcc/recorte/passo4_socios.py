"""Passo 4: sócios das empresas do recorte.

Grava socio.csv (intermediário, ainda com o cnpj_basico). Cada sócio ganha um
id sequencial, na ordem do arquivo da Receita: o mesmo id nos dois bancos.

País: a Receita só preenche o país do sócio de origem estrangeira. No sócio
pessoa jurídica ou física com o país vazio, entra o 105 (Brasil); o sócio
estrangeiro sem país continua nulo (config.PAIS_BRASIL e SOCIOS_DO_BRASIL).
"""
import time

from ..esquema import COLUNAS_ETAPA
from .config import FAIXAS_ETARIAS, PAIS_BRASIL, SOCIOS_DO_BRASIL, TIPOS_SOCIO
from .conversao import conversor_codigo, conversor_data
from .leitura import abrir_csv, cnpj_da_linha, membros, registros, separar
from .saida import escritor, mostrar


def passo_socios(zip_externo, encontradas, pasta, rel, uso, estat, limite):
    """Passo 4: grava os sócios das empresas do recorte, com id sequencial e país."""
    origem = "Socios"
    tipo = conversor_codigo(rel, origem, "identificador_socio", permitidos=TIPOS_SOCIO)
    qualificacao = conversor_codigo(rel, origem, "qualificacao_socio", obrigatorio=True,
                                    uso=uso["qualificacao_socio"])
    qualif_repr = conversor_codigo(rel, origem, "qualificacao_representante_legal",
                                   uso=uso["qualificacao_socio"])
    pais = conversor_codigo(rel, origem, "pais", uso=uso["pais"])
    faixa = conversor_codigo(rel, origem, "faixa_etaria", permitidos=FAIXAS_ETARIAS)
    d_entrada = conversor_data(rel, origem, "data_entrada_sociedade")
    proximo_id = 1
    pais_brasil = 0   # sócios com o país vazio que receberam o 105 (Brasil)
    with escritor(pasta / "socio.csv", COLUNAS_ETAPA["socio"]) as w:
        for info in membros(zip_externo, origem):
            inicio, lidos, gravados = time.perf_counter(), 0, 0
            with abrir_csv(zip_externo, info) as f:
                for registro in registros(f, rel, origem, limite):
                    lidos += 1
                    cnpj = cnpj_da_linha(registro, rel, origem)
                    if cnpj is None or cnpj not in encontradas:
                        continue
                    c = separar(registro, 11, rel, origem)
                    if c is None:
                        continue
                    identificador = tipo(c[1])
                    pais_socio = pais(c[6])
                    if not c[6].strip() and identificador in SOCIOS_DO_BRASIL:
                        pais_socio = PAIS_BRASIL
                        pais_brasil += 1
                    w.writerow([proximo_id, c[0], identificador, c[2], c[3], qualificacao(c[4]),
                                d_entrada(c[5]), pais_socio, c[7], c[8], qualif_repr(c[9]), faixa(c[10])])
                    proximo_id += 1
                    gravados += 1
            estat["socio"] += gravados
            mostrar(origem, info, lidos, gravados, inicio)
    if pais_brasil:
        rel.conta(origem, f"país vazio em sócio pessoa jurídica ou física virou {PAIS_BRASIL} (BRASIL)", pais_brasil)
        uso["pais"][PAIS_BRASIL] += pais_brasil   # o 105 precisa existir na tabela pais (chave estrangeira)
