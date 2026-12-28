"""A ordem dos passos da geração do recorte.

  tabelas de códigos -> passo 1 (estabelecimentos) -> passo 2 (SIMPLES)
  -> passo 3 (empresas) -> passo 4 (sócios) -> consistência
  -> gravação das tabelas de códigos -> passo 5 (junção e faz_parte)
  -> relatorio_recorte.txt -> contagens.json

O contagens.json é apagado no começo e gravado por último: se ele não existe,
a geração não terminou, e o carregador dos bancos se recusa a carregar.
"""
import json
import time
import zipfile
from collections import Counter
from datetime import datetime

from ..esquema import ARQUIVO_CONTAGENS, COLUNAS, TABELAS_CODIGOS
from ..formato import numero
from .consistencia import remover_orfaos
from .erros import ErroRecorte
from .leitura import conferir_zip
from .passo1_estabelecimentos import passo_estabelecimentos
from .passo2_simples import passo_simples
from .passo3_empresas import passo_empresas
from .passo4_socios import passo_socios
from .passo5_juntar import passo_juntar
from .passo_codigos import gravar_tabelas_codigos, ler_tabelas_codigos
from .relatorio import ARQUIVO as ARQUIVO_RELATORIO
from .relatorio import Relatorio, atualizar_relatorio, escrever_relatorio


def gravar_contagens(pasta, contagens):
    """Grava o contagens.json de uma vez só (arquivo .parcial e depois troca o nome)."""
    destino = pasta / ARQUIVO_CONTAGENS
    parcial = destino.with_name(destino.name + ".parcial")
    parcial.write_text(json.dumps(contagens, ensure_ascii=False, indent=2), encoding="utf-8")
    parcial.replace(destino)


def gerar(caminho_zip, filtro, pasta, limite=None):
    """Geração completa: lê o zip da Receita e grava os CSVs do recorte em `pasta`."""
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / ARQUIVO_CONTAGENS).unlink(missing_ok=True)  # só volta a existir se tudo terminar

    rel, estat = Relatorio(), Counter()
    uso = {tabela: Counter() for tabela in TABELAS_CODIGOS}
    inicio = time.perf_counter()
    print(f"Recorte CNAE {', '.join(filtro.prefixos)} -> {pasta}", flush=True)
    with zipfile.ZipFile(caminho_zip) as z:
        conferir_zip(z)
        print("Tabelas de códigos", flush=True)
        tabelas = ler_tabelas_codigos(z, rel)
        print("Passo 1/5: estabelecimentos com o CNAE como principal", flush=True)
        selecionadas = passo_estabelecimentos(z, filtro, pasta, rel, uso, estat, limite)
        print(f"  {numero(len(selecionadas))} empresas no recorte", flush=True)
        print("Passo 2/5: SIMPLES e MEI dessas empresas", flush=True)
        simples = passo_simples(z, selecionadas, rel, estat, limite)
        print("Passo 3/5: empresas", flush=True)
        encontradas = passo_empresas(z, selecionadas, simples, pasta, rel, uso, estat, limite)
        del simples
        print("Passo 4/5: sócios", flush=True)
        passo_socios(z, encontradas, pasta, rel, uso, estat, limite)

    if len(encontradas) < len(selecionadas):
        print(f"Removendo estabelecimentos de {numero(len(selecionadas) - len(encontradas))} "
              "empresas ausentes do arquivo Empresas", flush=True)
        remover_orfaos(pasta, encontradas, estat)
    del selecionadas, encontradas
    faltantes = gravar_tabelas_codigos(tabelas, uso, pasta, estat)
    print("Passo 5/5: estabelecimento empresarial (estabelecimento + empresa) e faz_parte", flush=True)
    passo_juntar(pasta, estat)
    duracao = time.perf_counter() - inicio
    print("\n".join(escrever_relatorio(pasta, caminho_zip, limite, filtro, estat, rel, faltantes, duracao)))

    gravar_contagens(pasta, {
        "cnae": list(filtro.prefixos),
        "limite": limite,
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "tabelas": {tabela: estat[tabela] for tabela in COLUNAS},
    })
    print(f"\nPronto em {duracao / 60:.1f} min. Arquivos em {pasta}")


def so_juntar(pasta):
    """--so-juntar: roda só o passo 5 sobre os CSVs intermediários de uma geração
    anterior e atualiza o relatório e o contagens.json (o resto do relatório,
    que veio da leitura do zip, continua valendo)."""
    for nome in ("empresa.csv", "estabelecimento.csv", "socio.csv", ARQUIVO_CONTAGENS, ARQUIVO_RELATORIO):
        if not (pasta / nome).is_file():
            raise ErroRecorte(f"--so-juntar precisa de {pasta / nome} (CSVs intermediários de uma geração anterior)")
    arquivo_contagens = pasta / ARQUIVO_CONTAGENS
    contagens = json.loads(arquivo_contagens.read_text(encoding="utf-8"))
    estat = Counter(contagens["tabelas"])
    arquivo_contagens.unlink()  # só volta a existir se tudo terminar
    inicio = time.perf_counter()
    print(f"Passo 5/5 (--so-juntar): estabelecimento empresarial e faz_parte em {pasta}", flush=True)
    passo_juntar(pasta, estat)
    duracao = time.perf_counter() - inicio
    print("\n".join(atualizar_relatorio(pasta, estat, duracao)))

    contagens["tabelas"] = {tabela: estat[tabela] for tabela in COLUNAS}
    contagens["passo_5_refeito_em"] = datetime.now().isoformat(timespec="seconds")
    gravar_contagens(pasta, contagens)
    print(f"\nPronto em {duracao / 60:.1f} min. Arquivos em {pasta}")
