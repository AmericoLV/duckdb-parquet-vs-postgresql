r"""Conferência entre os dois bancos (etapa 4): os mesmos dados no PostgreSQL e no DuckDB/Parquet.

Em cada tabela, a mesma consulta roda nos dois bancos e resume cada coluna:
quantos valores não nulos, a soma (números), a menor e a maior data e a soma
dos dias desde 01/01/1900 (datas), quantos verdadeiros (booleanos) e o total de
caracteres (textos). Se todos os resumos são iguais, os dois bancos guardam os
mesmos dados. O resultado vai para medicoes\conferencia\conferencia_<data>.txt.

  impressao_digital() ... a consulta que resume as colunas de uma tabela
  iguais() .............. compara dois valores, aceitando "t" = "true" e 1.50 = 1.5
  conferir() ............ a etapa inteira, chamada pelo 4_conferir_bancos.py
"""
import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from . import caminhos
from .esquema import TABELAS, ler_tabelas_sql
from .formato import numero
from .medicao import memoria_livre_mb

BOOLEANOS = {"t": "true", "true": "true", "f": "false", "false": "false"}


def tabela_csv(texto):
    """(cabeçalho, linhas) de uma saída em CSV do psql ou do DuckDB."""
    linhas = list(csv.reader(io.StringIO(texto)))
    return (linhas[0], linhas[1:]) if linhas else ([], [])


def impressao_digital(tabela, colunas):
    """Uma consulta que resume cada coluna da tabela, com o mesmo texto nos dois bancos.

    colunas = {nome: tipo do PostgreSQL}, como em esquema.ler_tabelas_sql()."""
    partes = ["count(*) AS linhas"]
    for nome, tipo in colunas.items():
        partes.append(f"count({nome}) AS n_{nome}")
        if tipo in ("smallint", "integer") or tipo.startswith("numeric"):
            partes.append(f"sum({nome}) AS soma_{nome}")
        elif tipo == "date":
            partes += [f"min({nome}) AS min_{nome}", f"max({nome}) AS max_{nome}",
                       f"sum({nome} - DATE '1900-01-01') AS dias_{nome}"]
        elif tipo == "boolean":
            partes.append(f"count(*) FILTER (WHERE {nome}) AS verdadeiros_{nome}")
        else:
            partes.append(f"sum(length({nome})) AS caracteres_{nome}")
    return f"SELECT {', '.join(partes)} FROM {tabela};"


def iguais(a, b):
    """True se os dois bancos escreveram o mesmo valor, mesmo com grafias diferentes:
    o psql escreve booleanos como t/f e o DuckDB como true/false."""
    if a == b:
        return True
    if a.lower() in BOOLEANOS:
        return BOOLEANOS[a.lower()] == BOOLEANOS.get(b.lower())
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return False


def conferir(psql, duckdb, banco_pg=caminhos.BANCO_POSTGRESQL, pasta_saida=caminhos.MEDICOES_CONFERENCIA):
    """Compara as 10 tabelas nos dois bancos e grava o resultado.

    duckdb é um banco_duckdb.DuckDB com a pasta do TCC como raiz (de onde as views leem os Parquet).
    Devolve (tudo igual?, arquivo gravado)."""
    inicio = datetime.now()
    versao_pg = psql.versao(banco_pg)
    versao_ddb = duckdb.consulta("SELECT version() AS v", banco=":memory:")[0]["v"]
    livre = memoria_livre_mb()
    relatorio = [f"Conferência PostgreSQL x DuckDB/Parquet: {inicio:%d/%m/%Y %H:%M}",
                 f"PostgreSQL {versao_pg} (banco {banco_pg})   DuckDB {versao_ddb} ({duckdb.banco.name})",
                 "Memória livre do computador no início: " + ("não medida" if livre is None else f"{livre:.0f} MB"),
                 "",
                 "Em cada tabela, a mesma consulta resumiu cada coluna nos dois bancos: valores não nulos,",
                 "somas (números), menor e maior data e soma dos dias (datas), verdadeiros (booleanos) e",
                 "total de caracteres (textos).",
                 ""]
    tudo_igual = True

    def mostrar(linha=""):
        print(linha, flush=True)
        relatorio.append(linha)

    for linha in relatorio:
        print(linha)
    tipos = ler_tabelas_sql(caminhos.SQL_CRIAR_TABELAS)
    resumos = 0
    for tabela in TABELAS:
        sql = impressao_digital(tabela, tipos[tabela])
        cab_pg, val_pg = tabela_csv(psql.sql(banco_pg, sql, "--csv"))
        cab_ddb, val_ddb = tabela_csv(duckdb(sql, duckdb.banco)[0])
        diferencas = [c for c, a, b in zip(cab_pg, val_pg[0], val_ddb[0]) if not iguais(a, b)]
        ok = cab_pg == cab_ddb and not diferencas
        tudo_igual &= ok
        resumos += len(cab_pg) - 1
        situacao = "iguais" if ok else "DIFERENTES: " + ", ".join(diferencas[:5])
        mostrar(f"  {tabela:34} {numero(int(val_pg[0][0])):>12} linhas  {len(cab_pg) - 1:>3} resumos  {situacao}")

    mostrar("")
    mostrar(f"Resultado: {numero(resumos)} resumos de coluna comparados; "
            + ("os dois bancos têm os mesmos dados." if tudo_igual else "HÁ DIFERENÇAS (veja acima)."))
    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / f"conferencia_{inicio:%Y-%m-%d_%H%M}.txt"
    n = 2
    while destino.exists():
        destino, n = pasta_saida / f"conferencia_{inicio:%Y-%m-%d_%H%M}_{n}.txt", n + 1
    destino.write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print(f"Gravado em {destino}")
    return tudo_igual, destino
