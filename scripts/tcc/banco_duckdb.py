r"""Banco DuckDB/Parquet: acesso pelo duckdb.exe e criação do banco a partir do recorte (etapa 3).

O banco tem duas partes: os dados, um arquivo Parquet por tabela em
dados\parquet, e o bancos\duckdb\tcc_cnpj.duckdb, que guarda só uma view por
tabela, com o nome da tabela do PostgreSQL, que lê o seu Parquet. Os scripts SQL
usam caminhos relativos à pasta do TCC (dados/parquet/<tabela>.parquet), então
todo processo do DuckDB roda com ela como pasta atual. Usa o DuckDB de
ferramentas\duckdb.exe (o programa de linha de comando oficial), então não
precisa instalar nada no Python.

  DuckDB .............. roda o duckdb.exe, um processo por comando
  ler_sql_parquet() ... separa o 01_gerar_parquet.sql em SET e um COPY por tabela
  problemas_sql() ..... confere colunas e tipos do 01_gerar_parquet.sql com o PostgreSQL
  problemas_csv() ..... confere a ordem das colunas com o cabeçalho de cada CSV
  problemas_views() ... confere que o 02_criar_views.sql lê os Parquet de dados\parquet
  criar() ............. a etapa inteira, chamada pelo 3_criar_banco_duckdb.py
  criar_views() ....... só o 02_criar_views.sql (opção --so-views)

Passos do criar()
  1. confere os dois scripts SQL com o PostgreSQL, com os CSVs e com a pasta dos
     Parquet (fora do cronômetro)
  2. roda cada COPY num processo separado do DuckDB: lê o CSV e grava o Parquet.
     De cada processo mede o tempo, a memória máxima, o tempo de processador e
     os bytes lidos e gravados
  3. roda o 02_criar_views.sql no tcc_cnpj.duckdb (também medido)
  4. fora do cronômetro, confere as linhas de cada tabela com o contagens.json,
     os tipos lidos do Parquet e que todo estabelecimento tem o CNAE do recorte como principal
Cada geração grava as medições em medicoes\duckdb, sem apagar as anteriores.
"""
import csv
import io
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime

from . import caminhos
from .erros import ErroTCC
from .esquema import (TABELAS, ler_contagens, ler_tabelas_sql, prefixos_cnae, rotulo_recorte, sem_comentarios,
                      tipo_duckdb)
from .formato import numero
from .medicao import MB, gravar_csv, medir_processo, memoria_livre_mb, nome_medicao

# O banco e os Parquet, relativos à raiz do DuckDB: a pasta do TCC (nos testes,
# uma pasta temporária com a mesma estrutura). Os scripts SQL usam PARQUET_RELATIVO.
PARQUET_RELATIVO = caminhos.PASTA_PARQUET.relative_to(caminhos.RAIZ)    # dados\parquet
BANCO_RELATIVO = caminhos.BANCO_DUCKDB.relative_to(caminhos.RAIZ)       # bancos\duckdb\tcc_cnpj.duckdb


class DuckDB:
    """Roda o duckdb.exe com os comandos na entrada padrão, parando no primeiro erro.

    Cada chamada é um processo novo, com a raiz como pasta atual: os COPY e as
    views gravam e leem dados/parquet/<tabela>.parquet a partir dela. O
    preâmbulo (os SET do 01_gerar_parquet.sql) roda antes de cada comando."""

    def __init__(self, exe, raiz=caminhos.RAIZ, preambulo=(), pasta_csv=None):
        self.exe = str(exe)
        self.raiz = raiz
        self.banco = raiz / BANCO_RELATIVO
        self.pasta_parquet = raiz / PARQUET_RELATIVO
        self.preambulo = list(preambulo)
        if pasta_csv is not None:
            caminho = pasta_csv.as_posix().replace("'", "''")
            self.preambulo.append(f"SET file_search_path = '{caminho}';")

    def __call__(self, sql, banco=":memory:"):
        """Devolve (saída em CSV, com nulo = campo vazio, como no psql; medição do processo)."""
        entrada = "\n".join([".nullvalue ''", *self.preambulo, sql]) + "\n"
        processo = subprocess.Popen([self.exe, str(banco), "-bail", "-batch", "-csv"], cwd=self.raiz,
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        saida, erro = processo.communicate(entrada.encode("utf-8"))
        medicao = medir_processo(processo)
        saida, erro = saida.decode("utf-8", "replace"), erro.decode("utf-8", "replace")
        if processo.returncode != 0 or erro.strip():
            raise ErroTCC("o DuckDB recusou o comando:\n"
                          + (erro.strip() or saida.strip() or f"código de saída {processo.returncode}"))
        return saida, medicao

    def consulta(self, sql, banco=None):
        """Linhas do resultado como dicionários. Por padrão, no tcc_cnpj.duckdb."""
        saida, _ = self(sql, self.banco if banco is None else banco)
        return list(csv.DictReader(io.StringIO(saida)))

    def versao(self):
        return subprocess.run([self.exe, "-version"], capture_output=True, text=True).stdout.strip()


# ----------------------------------------------------------------------------
# Leitura e conferência do 01_gerar_parquet.sql
# ----------------------------------------------------------------------------
@dataclass
class Copia:
    tabela: str
    csv: str
    colunas: dict   # nome -> tipo do DuckDB, na ordem do CSV
    sql: str


def ler_sql_parquet(caminho=caminhos.SQL_GERAR_PARQUET):
    """Separa o 01_gerar_parquet.sql em comandos SET (aplicados em todo processo
    do DuckDB) e um COPY por tabela, com a lista de colunas de cada um."""
    preambulo, copias = [], []
    for comando in (c.strip() for c in sem_comentarios(caminho.read_text(encoding="utf-8")).split(";")):
        if not comando:
            continue
        if comando.upper().startswith("SET "):
            preambulo.append(comando + ";")
        elif comando.upper().startswith("COPY"):
            origem = re.search(r"read_csv\('([^']+)'", comando)
            destino = re.search(r"TO '" + re.escape(PARQUET_RELATIVO.as_posix()) + r"/(\w+)\.parquet'", comando)
            bloco = re.search(r"columns\s*=\s*\{(.*?)\}", comando, re.S)
            if not (origem and destino and bloco):
                raise ErroTCC(f"não entendi este COPY do {caminho.name}. Cada COPY lê um CSV com "
                              "read_csv('<tabela>.csv', ...), lista as colunas em columns = {...} e grava em "
                              f"'{PARQUET_RELATIVO.as_posix()}/<tabela>.parquet':\n{comando[:200]}")
            colunas = dict(re.findall(r"'(\w+)'\s*:\s*'([^']+)'", bloco[1]))
            copias.append(Copia(destino[1], origem[1], colunas, comando + ";"))
        else:
            raise ErroTCC(f"o {caminho.name} só deve ter comandos SET e COPY:\n{comando[:200]}")
    return preambulo, copias


def problemas_sql(copias, tipos_pg):
    """Diferenças entre os COPY do 01_gerar_parquet.sql e as tabelas do PostgreSQL.
    Lista vazia = tudo certo."""
    problemas = []
    if sorted(c.tabela for c in copias) != sorted(TABELAS):
        problemas.append("o 01_gerar_parquet.sql deveria ter um COPY para cada uma das 10 tabelas")
    for c in copias:
        if c.csv != f"{c.tabela}.csv":
            problemas.append(f"{c.tabela}: o COPY lê {c.csv}, esperado {c.tabela}.csv")
        esperado = tipos_pg.get(c.tabela)
        if esperado is None:
            problemas.append(f"{c.tabela}: não existe no 01_criar_tabelas.sql do PostgreSQL")
        elif list(esperado) != list(c.colunas):
            problemas.append(f"{c.tabela}: as colunas (ou a ordem delas) diferem das do PostgreSQL")
        else:
            for coluna, tipo in c.colunas.items():
                if tipo_duckdb(esperado[coluna]) != tipo.upper():
                    problemas.append(f"{c.tabela}.{coluna}: {tipo} no DuckDB, {esperado[coluna]} no PostgreSQL")
    return problemas


def problemas_csv(copias, pasta):
    """Diferenças entre as colunas de cada COPY e o cabeçalho do CSV. Lista vazia = tudo certo."""
    problemas = []
    for c in copias:
        arquivo = pasta / c.csv
        if not arquivo.is_file():
            problemas.append(f"{c.tabela}: não achei {arquivo}")
            continue
        with open(arquivo, encoding="utf-8", newline="") as f:
            cabecalho = next(csv.reader(f))
        if cabecalho != list(c.colunas):
            problemas.append(f"{c.tabela}: o cabeçalho do CSV não tem as colunas do COPY, na mesma ordem")
    return problemas


_VIEW = re.compile(r"CREATE OR REPLACE VIEW (\w+) AS\s+SELECT \* FROM read_parquet\('([^']+)'\)")


def problemas_views(caminho=caminhos.SQL_CRIAR_VIEWS):
    """Diferenças entre o 02_criar_views.sql e o esperado: uma view por tabela, cada uma
    lendo dados/parquet/<tabela>.parquet. Lista vazia = tudo certo.

    Pega o caso de a pasta dos Parquet mudar em caminhos.py e não no SQL (ou o
    contrário): sem esta conferência, as views só falhariam na primeira consulta."""
    lidas = dict(_VIEW.findall(sem_comentarios(caminho.read_text(encoding="utf-8"))))
    problemas = []
    for t in TABELAS:
        esperado = f"{PARQUET_RELATIVO.as_posix()}/{t}.parquet"
        if t not in lidas:
            problemas.append(f"{caminho.name}: falta a view {t}")
        elif lidas[t] != esperado:
            problemas.append(f"{caminho.name}: a view {t} lê '{lidas[t]}', esperado '{esperado}'")
    return problemas


# ----------------------------------------------------------------------------
# Conferências do banco pronto
# ----------------------------------------------------------------------------
def contar_linhas(duckdb):
    """{tabela: linhas} lidas pelas views (o DuckDB conta pelos metadados do Parquet)."""
    return {r["tabela"]: int(r["linhas"]) for r in duckdb.consulta(
        " UNION ALL ".join(f"SELECT '{t}' AS tabela, count(*) AS linhas FROM {t}" for t in TABELAS))}


def tipos_errados(duckdb, tipos_pg):
    """(colunas lidas, colunas cujo tipo no Parquet não equivale ao do PostgreSQL)."""
    gravados = duckdb.consulta("SELECT table_name, column_name, data_type FROM information_schema.columns "
                               "ORDER BY table_name, ordinal_position")
    lidas = [r for r in gravados if r["table_name"] in tipos_pg]
    errados = [f"{r['table_name']}.{r['column_name']}: {r['data_type']}" for r in lidas
               if tipo_duckdb(tipos_pg[r["table_name"]].get(r["column_name"], "")) != r["data_type"]]
    return len(lidas), errados


def sem_cnae(duckdb, prefixos):
    """Quantos estabelecimentos não têm nenhum dos CNAEs do recorte como principal."""
    tem_cnae = " OR ".join(f"lpad(CAST(e.cnae_fiscal_principal AS VARCHAR), 7, '0') LIKE '{p}%'" for p in prefixos)
    return duckdb.consulta(f"""
        SELECT count(*) AS n FROM estabelecimento_empresarial e
        WHERE NOT ({tem_cnae})""")[0]["n"]


def _memoria(mb):
    return "não medida" if mb is None else f"{numero(mb / 1024, 1)} GB"


# ----------------------------------------------------------------------------
# A etapa
# ----------------------------------------------------------------------------
def criar(pasta_dados, raiz=caminhos.RAIZ, exe=caminhos.DUCKDB_EXE, pasta_medicoes=caminhos.MEDICOES_DUCKDB):
    """Gera os Parquet e as views a partir dos CSVs de pasta_dados e confere o resultado.

    raiz é a pasta do TCC: os Parquet vão para raiz\\dados\\parquet e as views para
    raiz\\bancos\\duckdb\\tcc_cnpj.duckdb. Devolve o arquivo de medições. Se a
    conferência não bater, levanta ErroTCC depois de gravar as medições."""
    esperado = ler_contagens(pasta_dados)
    if esperado.get("limite"):
        print(f"ATENÇÃO: estes CSVs são um TESTE (só {esperado['limite']} linhas por arquivo da Receita).")
    if not exe.is_file():
        raise ErroTCC(f"não achei o DuckDB em {exe}")
    for sql in (caminhos.SQL_GERAR_PARQUET, caminhos.SQL_CRIAR_VIEWS, caminhos.SQL_CRIAR_TABELAS):
        if not sql.is_file():
            raise ErroTCC(f"não achei {sql}")

    preambulo, copias = ler_sql_parquet()
    tipos_pg = ler_tabelas_sql(caminhos.SQL_CRIAR_TABELAS)
    problemas = problemas_sql(copias, tipos_pg) + problemas_csv(copias, pasta_dados) + problemas_views()
    if problemas:
        raise ErroTCC("os scripts SQL do DuckDB não conferem com o PostgreSQL, com os CSVs ou com a pasta "
                      "dos Parquet:\n  " + "\n  ".join(problemas))
    print("Esquema conferido: as 10 tabelas têm as colunas, a ordem e os tipos do PostgreSQL.")

    duckdb = DuckDB(exe, raiz, preambulo, pasta_dados)
    pasta_parquet = duckdb.pasta_parquet
    pasta_parquet.mkdir(parents=True, exist_ok=True)
    duckdb.banco.parent.mkdir(parents=True, exist_ok=True)
    versao = duckdb.versao()
    config = duckdb.consulta("SELECT current_setting('threads') AS threads, "
                             "current_setting('memory_limit') AS memory_limit, "
                             "current_setting('preserve_insertion_order') AS preserve_insertion_order",
                             banco=":memory:")[0]
    livre_antes = memoria_livre_mb()
    inicio_geracao = datetime.now()
    print(f"Geração dos Parquet a partir de {pasta_dados} com o DuckDB {versao} "
          f"(threads={config['threads']}, memory_limit={config['memory_limit']}); "
          f"memória livre: {_memoria(livre_antes)}")

    etapas = []

    def cronometrar(etapa, sql, banco=":memory:", ao_falhar=None):
        print(f"  {etapa} ...", end=" ", flush=True)
        inicio = time.perf_counter()
        try:
            _, medicao = duckdb(sql, banco)
        except ErroTCC:
            if ao_falhar:
                ao_falhar()
            raise
        segundos = time.perf_counter() - inicio
        etapas.append({"etapa": etapa, "segundos": segundos, **medicao})
        print(f"{segundos:.1f}s  memória máx. {numero(medicao.get('memoria_maxima_mb', 0))} MB", flush=True)

    for c in copias:
        destino = pasta_parquet / f"{c.tabela}.parquet"
        destino.unlink(missing_ok=True)
        cronometrar(f"parquet {c.tabela}", c.sql, ao_falhar=lambda d=destino: d.unlink(missing_ok=True))
    cronometrar("02_criar_views.sql", caminhos.SQL_CRIAR_VIEWS.read_text(encoding="utf-8"), banco=duckdb.banco)
    livre_depois = memoria_livre_mb()
    total = sum(e["segundos"] for e in etapas)

    # Medições
    base = nome_medicao(pasta_medicoes, "geracao_parquet", inicio_geracao, rotulo_recorte(esperado))
    campos = ["etapa", "segundos", "memoria_maxima_mb", "cpu_segundos", "lidos_mb", "gravados_mb"]
    linhas_csv = [[e["etapa"], *(f"{e.get(c, 0):.2f}" for c in campos[1:])] for e in etapas]
    linhas_csv.append(["total", f"{total:.2f}", f"{max(e.get('memoria_maxima_mb', 0) for e in etapas):.2f}",
                       *(f"{sum(e.get(c, 0) for e in etapas):.2f}" for c in campos[3:])])
    gravar_csv(base.with_suffix(".csv"), campos, linhas_csv)

    # Conferência, fora do cronômetro
    problemas = []
    linhas = contar_linhas(duckdb)
    tamanhos = {t: ((pasta_dados / f"{t}.csv").stat().st_size, (pasta_parquet / f"{t}.parquet").stat().st_size)
                for t in TABELAS}
    print("\nConferência (linhas no Parquet x linhas do recorte; tamanho do CSV e do Parquet)")
    for t in TABELAS:
        previsto = esperado["tabelas"][t]
        situacao = "ok" if linhas.get(t) == previsto else f"DIFERENTE (esperado {numero(previsto)})"
        if situacao != "ok":
            problemas.append(f"{t}: {numero(linhas.get(t, 0))} linhas no Parquet, {numero(previsto)} no recorte")
        print(f"  {t:34} {numero(linhas.get(t, 0)):>12} {situacao:>24}"
              f"  CSV {numero(tamanhos[t][0] / MB, 1):>9} MB  Parquet {numero(tamanhos[t][1] / MB, 1):>8} MB")

    lidas, errados = tipos_errados(duckdb, tipos_pg)
    if errados or lidas != sum(len(v) for v in tipos_pg.values()):
        problemas.append("tipos lidos do Parquet diferentes dos do PostgreSQL: " + ", ".join(errados))
    print(f"Tipos lidos do Parquet: {lidas} colunas, "
          + ("todas com o tipo equivalente ao do PostgreSQL" if not errados else "DIFERENTES: " + ", ".join(errados)))

    prefixos = prefixos_cnae(esperado)
    if prefixos:
        n = sem_cnae(duckdb, prefixos)
        if n != "0":
            problemas.append(f"{n} estabelecimentos sem o CNAE do recorte como principal")
        print(f"Estabelecimentos sem o CNAE {', '.join(prefixos)} como principal: {n}")

    csv_total = sum(c for c, _ in tamanhos.values())
    parquet_total = sum(p for _, p in tamanhos.values())
    print(f"\nTempo total: {total:.1f} s   CSV: {numero(csv_total / MB, 1)} MB   "
          f"Parquet: {numero(parquet_total / MB, 1)} MB ({100 * parquet_total / csv_total:.1f}% do CSV)")

    with open(base.with_name(base.name + "_ambiente.txt"), "x", encoding="utf-8") as f:
        f.write(f"Geração dos arquivos Parquet: {inicio_geracao:%d/%m/%Y %H:%M}\n")
        f.write(f"DuckDB: {versao}\n")
        f.write(f"threads={config['threads']}  memory_limit={config['memory_limit']}  "
                f"preserve_insertion_order={config['preserve_insertion_order']}  compressão=snappy\n")
        f.write("Memória livre do computador: "
                + ("não medida\n" if livre_antes is None else f"{livre_antes:.0f} MB antes, {livre_depois:.0f} MB depois\n"))
        f.write(f"Dados: {pasta_dados}\n\n{'tabela':34} {'linhas':>12} {'CSV (bytes)':>15} {'Parquet (bytes)':>15}\n")
        for t in TABELAS:
            f.write(f"{t:34} {linhas.get(t, 0):>12} {tamanhos[t][0]:>15} {tamanhos[t][1]:>15}\n")
        f.write(f"{'total':34} {sum(linhas.values()):>12} {csv_total:>15} {parquet_total:>15}\n")
    print(f"Medições gravadas em {base.with_suffix('.csv')} e {base.name}_ambiente.txt")
    if problemas:
        raise ErroTCC("a conferência dos arquivos Parquet não bateu:\n  " + "\n  ".join(problemas))
    print("Geração concluída: os 10 arquivos Parquet conferem com o recorte.")
    return base.with_suffix(".csv")


def criar_views(raiz=caminhos.RAIZ, exe=caminhos.DUCKDB_EXE):
    """Só recria as views do tcc_cnpj.duckdb, sem tocar nos Parquet, e devolve as
    linhas que cada view lê. Serve, por exemplo, depois de mover a pasta do TCC."""
    if not exe.is_file():
        raise ErroTCC(f"não achei o DuckDB em {exe}")
    problemas = problemas_views()
    if problemas:
        raise ErroTCC("o 02_criar_views.sql não lê os Parquet da pasta esperada:\n  " + "\n  ".join(problemas))
    duckdb = DuckDB(exe, raiz)
    faltando = [t for t in TABELAS if not (duckdb.pasta_parquet / f"{t}.parquet").is_file()]
    if faltando:
        raise ErroTCC(f"faltam arquivos Parquet em {duckdb.pasta_parquet}: {', '.join(faltando)}. "
                      "Rode o 3_criar_banco_duckdb.py sem --so-views.")
    duckdb.banco.parent.mkdir(parents=True, exist_ok=True)
    duckdb(caminhos.SQL_CRIAR_VIEWS.read_text(encoding="utf-8"), duckdb.banco)
    return contar_linhas(duckdb)
