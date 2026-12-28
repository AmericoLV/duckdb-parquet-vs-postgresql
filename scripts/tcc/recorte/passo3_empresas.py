"""Passo 3: empresas do recorte, já com as colunas do SIMPLES e do MEI.

Grava empresa.csv (intermediário; o passo 5 o junta aos estabelecimentos) e
devolve o conjunto das empresas encontradas no arquivo Empresas.
"""
import time

from ..esquema import COLUNAS_ETAPA
from .config import PORTES
from .conversao import conversor_capital, conversor_codigo
from .estruturas import ConjuntoCnpj
from .leitura import abrir_csv, cnpj_da_linha, membros, registros, separar
from .saida import escritor, mostrar


def passo_empresas(zip_externo, selecionadas, simples, pasta, rel, uso, estat, limite):
    """Passo 3: grava as empresas do recorte, já com as colunas do SIMPLES."""
    origem = "Empresas"
    encontradas = ConjuntoCnpj()
    natureza = conversor_codigo(rel, origem, "natureza_juridica", obrigatorio=True,
                                uso=uso["natureza_juridica"])
    qualificacao = conversor_codigo(rel, origem, "qualificacao_responsavel", uso=uso["qualificacao_socio"])
    porte = conversor_codigo(rel, origem, "porte_empresa", permitidos=PORTES)
    capital = conversor_capital(rel, origem)
    with escritor(pasta / "empresa.csv", COLUNAS_ETAPA["empresa"]) as w:
        for info in membros(zip_externo, origem):
            inicio, lidos, gravados = time.perf_counter(), 0, 0
            with abrir_csv(zip_externo, info) as f:
                for registro in registros(f, rel, origem, limite):
                    lidos += 1
                    cnpj = cnpj_da_linha(registro, rel, origem)
                    if cnpj is None or cnpj not in selecionadas:
                        continue
                    c = separar(registro, 7, rel, origem)
                    if c is None:
                        continue
                    if not encontradas.adicionar(cnpj):
                        rel.conta(origem, "empresa repetida no arquivo Empresas (ficou o primeiro registro)")
                        continue
                    w.writerow([c[0], c[1], natureza(c[2]), qualificacao(c[3]), capital(c[4]),
                                porte(c[5]), c[6], *simples.colunas(cnpj)])
                    gravados += 1
            estat["empresa"] += gravados
            mostrar(origem, info, lidos, gravados, inicio)
    return encontradas
