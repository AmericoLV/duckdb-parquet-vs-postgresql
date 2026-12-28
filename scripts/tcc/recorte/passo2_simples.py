"""Passo 2: SIMPLES e MEI (Observação C) das empresas do recorte.

Nada é gravado aqui: os dados ficam na memória (DadosSimples) e entram como
colunas da empresa no passo 3. Pelo dicionário de dados, a opção é S (sim),
N (não) ou em branco ("outros"); em branco vira nulo.
"""
import time

from .conversao import ler_data
from .estruturas import DadosSimples
from .leitura import abrir_csv, cnpj_da_linha, membros, registros, separar
from .saida import mostrar


def passo_simples(zip_externo, selecionadas, rel, estat, limite):
    """Passo 2: guarda o SIMPLES/MEI das empresas do recorte (vai para a tabela empresa)."""
    origem = "Simples"
    dados = DadosSimples(selecionadas)
    for info in membros(zip_externo, origem):
        inicio, lidos, guardados = time.perf_counter(), 0, 0
        with abrir_csv(zip_externo, info) as f:
            for registro in registros(f, rel, origem, limite):
                lidos += 1
                cnpj = cnpj_da_linha(registro, rel, origem)
                if cnpj is None or cnpj not in selecionadas:
                    continue
                c = separar(registro, 7, rel, origem)
                if c is None:
                    continue
                datas = []
                for indice, coluna in ((2, "data_opcao_simples"), (3, "data_exclusao_simples"),
                                       (5, "data_opcao_mei"), (6, "data_exclusao_mei")):
                    valor = ler_data(c[indice])[0]
                    if valor < 0:
                        rel.conta(origem, f"data impossível virou nulo: {coluna}")
                        rel.exemplo(origem, f"data impossível virou nulo: {coluna}", c[indice])
                        valor = 0
                    datas.append(valor)
                for indice, coluna in ((1, "opcao_simples"), (4, "opcao_mei")):
                    opcao = c[indice].strip()
                    if not opcao:
                        rel.conta(origem, f"opção em branco (\"outros\" no dicionário) virou nulo: {coluna}")
                    elif opcao not in ("S", "N"):
                        rel.conta(origem, f"valor fora do domínio virou nulo: {coluna}")
                        rel.exemplo(origem, f"valor fora do domínio virou nulo: {coluna}", c[indice])
                if dados.guardar(cnpj, c[1].strip(), datas[:2], c[4].strip(), datas[2:]):
                    guardados += 1
                else:
                    rel.conta(origem, "empresa repetida no arquivo Simples (ficou o primeiro registro)")
        estat["simples_registros"] += guardados
        mostrar(origem, info, lidos, guardados, inicio)
    return dados
