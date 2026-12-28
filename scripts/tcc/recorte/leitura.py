"""Leitura do zip da Receita: zip externo -> zips internos -> um CSV em cada.

Os CSVs da Receita não têm cabeçalho, usam ";" como separador, todo campo vem
entre aspas e o texto está em Latin-1 (dicionário de dados, item 1). Nada é
descompactado no disco: os arquivos são lidos em streaming, direto do zip.
"""
import csv
import re
import zipfile
from collections import deque
from contextlib import contextmanager

from .config import ARQUIVOS_RECEITA
from .erros import ErroRecorte


def membros(zip_externo, prefixo):
    """Zips internos de um tipo (ex.: Empresas0.zip ... Empresas9.zip), em ordem."""
    padrao = re.compile(r"(?:^|/)" + prefixo + r"(\d*)\.zip$", re.IGNORECASE)
    achados = []
    for info in zip_externo.infolist():
        m = padrao.search(info.filename)
        if m:
            achados.append((int(m.group(1) or 0), info))
    if not achados:
        raise ErroRecorte(f"não achei {prefixo}*.zip dentro de {zip_externo.filename}")
    return [info for _, info in sorted(achados, key=lambda par: par[0])]


def conferir_zip(zip_externo):
    """Confere, antes de ler qualquer coisa, que todos os arquivos estão no zip.

    Sem isso, um arquivo faltando só daria erro no meio da geração, depois de
    vários minutos de leitura."""
    for prefixo in ARQUIVOS_RECEITA:
        membros(zip_externo, prefixo)


@contextmanager
def abrir_csv(zip_externo, info):
    """Abre, para leitura em streaming, o CSV que está dentro de um zip interno."""
    with zip_externo.open(info) as f_externo, zipfile.ZipFile(f_externo) as zip_interno:
        with zip_interno.open(zip_interno.infolist()[0]) as f:
            yield f


def linhas_fisicas(f, bloco=1 << 23):
    """Linhas do arquivo, lidas em blocos de 8 MB (bem mais rápido que readline)."""
    resto = b""
    while True:
        dados = f.read(bloco)
        if not dados:
            break
        partes = (resto + dados).split(b"\n")
        resto = partes.pop()
        yield from partes
    if resto:
        yield resto


def registros(f, rel, origem, limite=None):
    """Registros lógicos de um CSV da Receita.

    Todo campo vem entre aspas, então um registro completo termina em aspas.
    Uma linha que não termina assim teve uma quebra de linha dentro de um campo:
    ela é juntada com as seguintes (até 5). Se nem assim fechar, a linha segue
    sozinha e vira "registro malformado" na leitura dos campos.
    """
    fisicas = linhas_fisicas(f)
    pendentes = deque()
    lidos = 0
    while limite is None or lidos < limite:
        linha = pendentes.popleft() if pendentes else next(fisicas, None)
        if linha is None:
            return
        if linha.endswith(b"\r"):
            linha = linha[:-1]
        if not linha:
            continue
        lidos += 1
        if linha.endswith(b'"'):
            yield linha
            continue
        juntas = [linha]
        while len(juntas) < 6:
            proxima = pendentes.popleft() if pendentes else next(fisicas, None)
            if proxima is None:
                break
            juntas.append(proxima.rstrip(b"\r"))
            if juntas[-1].endswith(b'"'):
                break
        unida = b"\n".join(juntas)
        if unida.endswith(b'"') and unida.count(b'"') % 2 == 0:
            rel.conta(origem, "registro com quebra de linha dentro de um campo (linhas juntadas)")
            yield unida
        else:
            pendentes.extendleft(reversed(juntas[1:]))
            yield linha


def separar(registro, n, rel, origem):
    """Divide um registro ("a";"b";...) em n campos de texto; None se malformado."""
    if b"\x00" in registro:
        registro = registro.replace(b"\x00", b"")
        rel.conta(origem, "caractere nulo (0x00) removido")
    texto = registro.decode("latin-1")
    # Caminho rápido: as únicas aspas são as que delimitam os campos.
    if texto.count('"') == 2 * n and texto[:1] == '"':
        partes = texto[1:-1].split('";"')
        if len(partes) == n:
            return partes
    # Caminho completo: aspas escapadas ou ";" dentro de um campo.
    try:
        partes = next(csv.reader([texto], delimiter=";", quotechar='"'))
    except (csv.Error, StopIteration):
        partes = None
    if partes is not None and len(partes) == n:
        rel.conta(origem, "registro com aspas dentro de um campo (lido pelo leitor CSV completo)")
        return partes
    rel.conta(origem, "registro malformado descartado")
    rel.exemplo(origem, "registro malformado descartado", texto[:160])
    return None


def cnpj_da_linha(registro, rel, origem):
    """CNPJ básico (bytes) direto da linha, sem separar os campos: '"12345678";...'."""
    if registro[:1] != b'"' or registro[9:12] != b'";"':
        rel.conta(origem, "registro fora do padrão (CNPJ ilegível) descartado")
        rel.exemplo(origem, "registro fora do padrão (CNPJ ilegível) descartado",
                    registro[:60].decode("latin-1"))
        return None
    return registro[1:9]
