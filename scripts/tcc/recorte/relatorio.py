"""Relatório do recorte: conta cada tratamento e escreve o relatorio_recorte.txt."""
from datetime import datetime

from ..esquema import COLUNAS
from ..formato import numero
from .config import SEM_DESCRICAO

ARQUIVO = "relatorio_recorte.txt"


class Relatorio:
    """Conta cada tratamento aplicado, por arquivo de origem, com até 3 exemplos."""

    def __init__(self):
        self.ocorrencias = {}
        self.exemplos = {}

    def conta(self, origem, descricao, n=1):
        chave = (origem, descricao)
        self.ocorrencias[chave] = self.ocorrencias.get(chave, 0) + n

    def exemplo(self, origem, descricao, valor):
        lista = self.exemplos.setdefault((origem, descricao), [])
        if len(lista) < 3 and valor not in lista:
            lista.append(valor)


def bloco_tabelas(estat):
    """Linhas do relatório: linhas por tabela final e o resumo da junção (passo 5)."""
    linhas = ["LINHAS POR TABELA"]
    for tabela in COLUNAS:
        linhas.append(f"  {tabela:34} {numero(estat[tabela]):>14}")
    repetidas = estat["estabelecimento_empresarial"] - (estat["empresa"] - estat["empresas_sem_estabelecimento"])
    linhas += [
        "",
        "ESTABELECIMENTO EMPRESARIAL (estabelecimento + empresa + SIMPLES numa tabela só)",
        f"  empresas distintas (cnpj_basico) ........ {numero(estat['empresa']):>14}",
        f"  linhas que repetem os dados da empresa .. {numero(repetidas):>14}"
        "  (outro estabelecimento da mesma empresa)",
        f"  empresas sem estabelecimento ............ {numero(estat['empresas_sem_estabelecimento']):>14}",
        f"  vínculos sócio x estabelecimento ........ {numero(estat['faz_parte']):>14}  (tabela faz_parte)",
    ]
    return linhas


def escrever_relatorio(pasta, caminho_zip, limite, filtro, estat, rel, faltantes, duracao):
    """Grava o relatorio_recorte.txt de uma geração completa e devolve as linhas."""
    total = estat["estabelecimento"] + estat.get("estabelecimento_sem_empresa_removidos", 0)
    linhas = [
        "RELATÓRIO DO RECORTE - base CNPJ da Receita Federal",
        f"Gerado em: {datetime.now():%d/%m/%Y %H:%M}   duração: {duracao / 60:.1f} min",
        f"Origem: {caminho_zip}",
        f"CNAE principal: {', '.join(filtro.prefixos)}",
    ]
    if limite:
        linhas.append(f"ATENÇÃO: teste com só as {numero(limite)} primeiras linhas de cada arquivo.")
    linhas += [""] + bloco_tabelas(estat)
    linhas += [
        "",
        "COMPOSIÇÃO DO RECORTE",
        f"  estabelecimentos lidos na base ...... {numero(estat['estabelecimentos_lidos']):>14}",
        f"  com o CNAE como principal ........... {numero(total):>14}",
        f"  com o CNAE só como secundária ....... {numero(estat['fora_so_como_secundaria']):>14}  (ficam de fora)",
        f"  com alguma CNAE secundária .......... {numero(estat['com_cnae_secundaria']):>14}"
        f"  ({(estat['com_cnae_secundaria'] / total * 100 if total else 0):4.1f}%)",
        f"  CNAEs secundárias, no total ......... {numero(estat['cnaes_secundarias']):>14}"
        f"  ({numero(estat['cnaes_secundarias'] / total if total else 0, 2)} por estabelecimento)",
        f"  empresas com registro no SIMPLES .... {numero(estat['simples_registros']):>14}",
        "  situação cadastral dos estabelecimentos do recorte:",
    ]
    for chave in sorted(k for k in estat if k.startswith("situacao_")):
        parte = estat[chave] / total * 100 if total else 0
        linhas.append(f"    {chave[9:]:18} {numero(estat[chave]):>14}  ({parte:4.1f}%)")
    removidos = estat.get("estabelecimento_sem_empresa_removidos", 0)
    linhas += ["", "CONSISTÊNCIA (para as chaves estrangeiras funcionarem)",
               f"  estabelecimentos sem empresa no arquivo Empresas, removidos: {numero(removidos)} "
               f"(com {numero(estat.get('cnae_secundaria_removidas', 0))} linhas de CNAE secundária)"]
    if faltantes:
        linhas.append(f"  códigos usados que não existem na tabela da Receita (entraram como \"{SEM_DESCRICAO}\"):")
        for tabela, lista in faltantes.items():
            detalhes = ", ".join(f"{codigo} ({numero(n)} linhas)" for codigo, n in lista)
            linhas.append(f"    {tabela}: {detalhes}")
    else:
        linhas.append("  todos os códigos usados existem nas tabelas da Receita")
    linhas += ["", "TRATAMENTOS APLICADOS (origem: descrição = ocorrências; exemplos)"]
    if not rel.ocorrencias:
        linhas.append("  nenhum")
    for (origem, descricao), n in sorted(rel.ocorrencias.items()):
        exemplos = rel.exemplos.get((origem, descricao))
        sufixo = f"   ex.: {' | '.join(map(str, exemplos))}" if exemplos else ""
        linhas.append(f"  {origem}: {descricao} = {numero(n)}{sufixo}")
    (pasta / ARQUIVO).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return linhas


def atualizar_relatorio(pasta, estat, duracao):
    """--so-juntar: troca só o bloco das tabelas e anota quando o passo 5 foi refeito.

    O resto do relatório (composição, consistência, tratamentos) veio da leitura
    do zip e continua valendo. Devolve as linhas do bloco novo."""
    caminho = pasta / ARQUIVO
    texto = caminho.read_text(encoding="utf-8")
    bloco = bloco_tabelas(estat)
    comeco, fim = texto.index("LINHAS POR TABELA"), texto.index("COMPOSIÇÃO DO RECORTE")
    texto = texto[:comeco] + "\n".join(bloco) + "\n\n" + texto[fim:]
    texto = texto.replace("\nOrigem:", f"\nPasso 5 refeito com --so-juntar em: {datetime.now():%d/%m/%Y %H:%M}"
                                       f"   duração: {duracao / 60:.1f} min\nOrigem:", 1)
    caminho.write_text(texto, encoding="utf-8")
    return bloco
