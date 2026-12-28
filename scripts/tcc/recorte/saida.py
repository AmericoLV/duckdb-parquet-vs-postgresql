"""Gravação dos CSVs e mensagens de progresso no terminal."""
import csv
import time
from contextlib import contextmanager


@contextmanager
def escritor(caminho, colunas, atomico=True):
    """CSV de saída: UTF-8, vírgula, aspas só quando precisa, cabeçalho, vazio = nulo.

    Com atomico=True (padrão), grava primeiro em <nome>.parcial e só troca pelo
    nome final quando terminou sem erro. Assim um CSV com o nome final está
    sempre completo; se a geração parar no meio (erro, Ctrl+C), o .parcial é
    apagado. O passo 5 usa atomico=False porque controla os próprios
    arquivos temporários."""
    destino = caminho.with_name(caminho.name + ".parcial") if atomico else caminho
    try:
        with open(destino, "w", encoding="utf-8", newline="", buffering=1 << 20) as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(colunas)
            yield w
    except BaseException:
        if atomico:
            destino.unlink(missing_ok=True)
        raise
    if atomico:
        destino.replace(caminho)


def mostrar(origem, info, lidos, gravados, inicio):
    """Uma linha de progresso por arquivo lido da Receita."""
    nome = info.filename.rsplit("/", 1)[-1]
    print(f"  {nome:24} {lidos:>12,} lidos  {gravados:>11,} no recorte  "
          f"{time.perf_counter() - inicio:7.1f}s".replace(",", "."), flush=True)
