r"""Consultas do benchmark: leitura, medição nos dois bancos e conferência dos resultados (etapas 5 e 6).

As 25 consultas ficam em consultas\, um arquivo .sql por consulta, com o mesmo
texto SQL nos dois bancos. A primeira linha de cada arquivo é "-- Cnn Título".

  ler_consultas() ............ as consultas da pasta consultas\, em ordem
  Pgbench .................... roda uma consulta no PostgreSQL com o pgbench, o
                               programa de benchmark que vem com o PostgreSQL, e
                               lê o tempo de cada execução no log dele (-l)
  medir_duckdb() ............. roda uma consulta várias vezes num processo do
                               duckdb.exe e lê o tempo de cada execução (.timer)
  digital_postgresql() e
  digital_duckdb() ........... número de linhas e soma de verificação do
                               resultado, para conferir que os dois bancos
                               devolvem o mesmo resultado (fora do cronômetro)
  CicloFrio .................. o ciclo de cada execução a frio: para o serviço do
                               PostgreSQL, esvazia o cache do Windows com o RAMMap
                               e inicia o serviço de novo; exige administrador
  configuracao_postgresql() .. parâmetros do servidor e conferência com o
                               00_configurar_servidor.sql, com o paralelismo
                               das tabelas e com a ordenação do banco
  estatisticas() ............. mediana, média, menor, maior e desvio-padrão

Os dois bancos usam o mesmo limite de memória (2 GB), o mesmo paralelismo
(8 linhas de execução) e a mesma ordenação dos textos (byte a byte): no DuckDB,
pelos SET de PREAMBULO_DUCKDB; no PostgreSQL, pelo 00_configurar_servidor.sql,
pelo parallel_workers das tabelas (01_criar_tabelas.sql) e pela ordenação C do
banco (banco_postgresql.ORDENACAO).
"""
import csv
import ctypes
import hashlib
import io
import re
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import caminhos
from .banco_postgresql import ORDENACAO
from .erros import ErroTCC
from .esquema import sem_comentarios

# Mesmo limite de memória e mesmo paralelismo do PostgreSQL. '2GiB' = 2.048 MB,
# a mesma unidade do '2GB' do PostgreSQL (no DuckDB, '2GB' seria 2.000.000.000 bytes).
PREAMBULO_DUCKDB = ("SET memory_limit = '2GiB';", "SET threads = 8;", "SET enable_progress_bar = false;")
SERVICO_POSTGRESQL = "postgresql-x64-17"
OPCOES_RAMMAP = ("-Ew", "-Es", "-Em", "-Et")   # processos, sistema, páginas modificadas, lista de espera
NULO = "#NULO#"                                  # como o nulo sai no CSV dos dois bancos, na conferência

_CABECALHO = re.compile(r"--\s*(C\d{2})\s+(.+)")
_TEMPO_DUCKDB = re.compile(r"Run Time \(s\): real (\d+(?:\.\d+)?)")
_NUMERO = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


@dataclass
class Consulta:
    id: str          # C01 ... C25
    titulo: str
    arquivo: Path
    sql: str         # sem os comentários, terminado em ;


def ler_consultas(pasta=caminhos.PASTA_CONSULTAS, escolhidas=None):
    """Consultas da pasta, em ordem. escolhidas: lista de ids (ex.: ["C01", "C13"])."""
    consultas = []
    for arquivo in sorted(pasta.glob("C*.sql")):
        texto = arquivo.read_text(encoding="utf-8-sig")
        cabecalho = _CABECALHO.match(texto.splitlines()[0]) if texto.strip() else None
        if not cabecalho:
            raise ErroTCC(f"{arquivo.name}: a primeira linha deve ser '-- Cnn Título'")
        sql = sem_comentarios(texto).strip()
        if sql.count(";") != 1 or not sql.endswith(";"):
            raise ErroTCC(f"{arquivo.name}: o arquivo deve ter um único comando SQL, terminado em ;")
        if ":" in re.sub(r"'[^']*'", "", sql):
            # O pgbench trata :nome como variável do script
            raise ErroTCC(f"{arquivo.name}: o SQL tem ':' fora de um texto entre aspas; use CAST(... AS ...) "
                          "no lugar de ::")
        consultas.append(Consulta(cabecalho[1], cabecalho[2].strip(), arquivo, sql))
    ids = [c.id for c in consultas]
    if not consultas:
        raise ErroTCC(f"não achei consultas (C*.sql) em {pasta}")
    if len(set(ids)) != len(ids):
        raise ErroTCC(f"há consultas com o mesmo número em {pasta}")
    if escolhidas:
        faltando = sorted(set(escolhidas) - set(ids))
        if faltando:
            raise ErroTCC(f"não achei as consultas {', '.join(faltando)} em {pasta}")
        consultas = [c for c in consultas if c.id in escolhidas]
    return consultas


# ----------------------------------------------------------------------------
# PostgreSQL: pgbench
# ----------------------------------------------------------------------------
def achar_pgbench(indicado=None, psql_exe=None):
    """pgbench.exe: o indicado ou o que está na pasta do psql.exe (vêm juntos no PostgreSQL)."""
    if indicado:
        if not Path(indicado).is_file():
            raise ErroTCC(f"não achei o pgbench em {indicado}")
        return str(indicado)
    if psql_exe:
        vizinho = Path(psql_exe).with_name("pgbench.exe" if sys.platform == "win32" else "pgbench")
        if vizinho.is_file():
            return str(vizinho)
    raise ErroTCC('não achei o pgbench. Indique o caminho com --pgbench '
                  '"C:\\Program Files\\PostgreSQL\\17\\bin\\pgbench.exe"')


def ler_log_pgbench(texto):
    """Tempos (s) de cada execução, na ordem, a partir do log do pgbench (-l).

    Cada linha do log é "cliente transação tempo_us script época época_us"."""
    execucoes = []
    for linha in texto.splitlines():
        campos = linha.split()
        if len(campos) < 6:
            continue
        if not campos[2].isdigit():   # failed ou skipped, no lugar do tempo
            raise ErroTCC(f"o pgbench registrou uma execução sem tempo ({campos[2]}): {linha}")
        execucoes.append((int(campos[1]), int(campos[2]) / 1e6))
    return [segundos for _, segundos in sorted(execucoes)]


class Pgbench:
    """Roda cada consulta com o pgbench: 1 cliente, sem concorrência, protocolo simples
    (o texto da consulta vai inteiro ao servidor e é analisado e planejado a cada
    execução, como no programa de linha de comando do DuckDB) e o log de cada transação
    (-l), que dá o tempo de cada execução em microssegundos."""

    def __init__(self, exe, psql, banco=caminhos.BANCO_POSTGRESQL):
        self.exe, self.psql, self.banco = str(exe), psql, banco

    def versao(self):
        return subprocess.run([self.exe, "--version"], capture_output=True, text=True).stdout.strip()

    def comando(self, consulta, execucoes, prefixo_log):
        return [self.exe, "-n", "-c", "1", "-j", "1", "-t", str(execucoes), "-M", "simple",
                "-f", str(consulta.arquivo), "-l", f"--log-prefix={prefixo_log}",
                "-h", self.psql.host, "-p", str(self.psql.porta), "-U", self.psql.usuario, self.banco]

    def medir(self, consulta, execucoes, pasta_log):
        """Executa a consulta execucoes vezes na mesma conexão e devolve o tempo de cada uma (s).
        O log do pgbench fica em pasta_log, com o número da consulta no nome."""
        pasta_log.mkdir(parents=True, exist_ok=True)
        prefixo = pasta_log / consulta.id
        r = subprocess.run(self.comando(consulta, execucoes, prefixo), env=self.psql.env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        logs = sorted(pasta_log.glob(f"{consulta.id}.*"))
        if r.returncode != 0 or not logs:
            raise ErroTCC(f"o pgbench falhou na {consulta.id}:\n{(r.stderr or r.stdout).strip()}")
        tempos = ler_log_pgbench("\n".join(p.read_text(encoding="utf-8") for p in logs))
        if len(tempos) != execucoes:
            raise ErroTCC(f"o pgbench registrou {len(tempos)} execuções da {consulta.id}, esperado {execucoes}")
        return tempos


# ----------------------------------------------------------------------------
# DuckDB: duckdb.exe com .timer
# ----------------------------------------------------------------------------
def _duckdb(exe, raiz, banco, script):
    processo = subprocess.Popen([str(exe), "-readonly", str(banco), "-bail", "-batch"], cwd=raiz,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return processo, script.encode("utf-8")


def medir_duckdb(consulta, execucoes, exe=caminhos.DUCKDB_EXE, raiz=caminhos.RAIZ, banco=caminhos.BANCO_DUCKDB):
    """Executa a consulta execucoes vezes num único processo do duckdb.exe, que abre o
    banco só para leitura, e devolve o tempo de cada execução (s), medido pelo próprio
    DuckDB (.timer). O resultado é descartado (.mode trash), sem ser mostrado."""
    script = "\n".join([*PREAMBULO_DUCKDB, ".mode trash", ".timer on", *([consulta.sql] * execucoes)]) + "\n"
    processo, entrada = _duckdb(exe, raiz, banco, script)
    saida, erro = processo.communicate(entrada)
    saida, erro = saida.decode("utf-8", "replace"), erro.decode("utf-8", "replace")
    if processo.returncode != 0 or erro.strip():
        raise ErroTCC(f"o DuckDB recusou a {consulta.id}:\n{erro.strip() or saida.strip()}")
    tempos = [float(t) for t in _TEMPO_DUCKDB.findall(saida)]
    if len(tempos) != execucoes:
        raise ErroTCC(f"o DuckDB mostrou {len(tempos)} tempos da {consulta.id}, esperado {execucoes}")
    return tempos


def configuracao_duckdb(exe=caminhos.DUCKDB_EXE, raiz=caminhos.RAIZ, banco=caminhos.BANCO_DUCKDB):
    """{parâmetro: valor} do DuckDB com o PREAMBULO_DUCKDB aplicado."""
    nomes = ("threads", "memory_limit", "enable_external_file_cache", "enable_object_cache",
             "preserve_insertion_order", "temp_directory")
    script = "\n".join([*PREAMBULO_DUCKDB, ".mode csv", ".headers off",
                        "SELECT name, value FROM duckdb_settings() WHERE name IN ("
                        + ", ".join(f"'{n}'" for n in nomes) + ") ORDER BY name;"]) + "\n"
    processo, entrada = _duckdb(exe, raiz, banco, script)
    saida, erro = processo.communicate(entrada)
    if processo.returncode != 0:
        raise ErroTCC(f"o DuckDB recusou a leitura da configuração:\n{erro.decode('utf-8', 'replace')}")
    return dict(csv.reader(io.StringIO(saida.decode("utf-8", "replace"))))


# ----------------------------------------------------------------------------
# Conferência dos resultados (fora do cronômetro)
# ----------------------------------------------------------------------------
def normalizar(valor):
    """Escreve o valor de um campo do mesmo jeito nos dois bancos: o PostgreSQL escreve
    t/f e 1234.50; o DuckDB, true/false e 1234.500."""
    if valor == NULO:
        return "\x00"
    if valor in ("t", "true"):
        return "true"
    if valor in ("f", "false"):
        return "false"
    if _NUMERO.fullmatch(valor):
        try:
            numero = Decimal(valor)
        except InvalidOperation:
            return valor
        if numero == numero.to_integral_value():
            return str(int(numero))
        return format(numero.quantize(Decimal("0.000001")).normalize(), "f")
    return valor


def digital(linhas):
    """(número de linhas, soma de verificação) de um resultado.

    A soma não depende da ordem das linhas: as listas de estabelecimentos não têm
    ORDER BY, e cada banco pode devolvê-las numa ordem diferente."""
    total, soma = 0, 0
    for linha in linhas:
        resumo = hashlib.blake2b("\x1f".join(normalizar(v) for v in linha).encode("utf-8"), digest_size=8)
        soma = (soma + int.from_bytes(resumo.digest(), "big")) % 2 ** 64
        total += 1
    return total, f"{soma:016x}"


def _digital_do_processo(processo, entrada, nome):
    processo.stdin.write(entrada)
    processo.stdin.close()
    with io.TextIOWrapper(processo.stdout, encoding="utf-8", newline="") as saida:
        resultado = digital(csv.reader(saida))
    with processo.stderr:
        erro = processo.stderr.read().decode("utf-8", "replace")
    processo.wait()
    if processo.returncode != 0 or erro.strip():
        raise ErroTCC(f"{nome} recusou a consulta:\n{erro.strip()}")
    return resultado


def digital_postgresql(psql, consulta, banco=caminhos.BANCO_POSTGRESQL):
    """Linhas e soma de verificação do resultado no PostgreSQL (COPY ... TO STDOUT, em CSV)."""
    comando = f"COPY ({consulta.sql.rstrip(';')}) TO STDOUT WITH (FORMAT csv, NULL '{NULO}');\n"
    processo = subprocess.Popen([*psql.base, "-d", banco, "-f", "-"], env=psql.env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return _digital_do_processo(processo, comando.encode("utf-8"), "o PostgreSQL")


def digital_duckdb(consulta, exe=caminhos.DUCKDB_EXE, raiz=caminhos.RAIZ, banco=caminhos.BANCO_DUCKDB):
    """Linhas e soma de verificação do resultado no DuckDB (.mode csv)."""
    script = "\n".join([*PREAMBULO_DUCKDB, ".mode csv", ".headers off", f".nullvalue {NULO}",
                        consulta.sql]) + "\n"
    processo, entrada = _duckdb(exe, raiz, banco, script)
    return _digital_do_processo(processo, entrada, "o DuckDB")


def plano_postgresql(psql, consulta, banco=caminhos.BANCO_POSTGRESQL):
    """Plano executado pelo PostgreSQL (EXPLAIN ANALYZE, com as páginas lidas)."""
    return psql.sql(banco, f"EXPLAIN (ANALYZE, BUFFERS) {consulta.sql}", "-tA")


def plano_duckdb(consulta, exe=caminhos.DUCKDB_EXE, raiz=caminhos.RAIZ, banco=caminhos.BANCO_DUCKDB):
    """Plano executado pelo DuckDB (EXPLAIN ANALYZE)."""
    processo, entrada = _duckdb(exe, raiz, banco, "\n".join([*PREAMBULO_DUCKDB, ".mode line",
                                                             f"EXPLAIN ANALYZE {consulta.sql}"]) + "\n")
    saida, erro = processo.communicate(entrada)
    if processo.returncode != 0:
        raise ErroTCC(f"o DuckDB recusou o EXPLAIN da {consulta.id}:\n{erro.decode('utf-8', 'replace')}")
    return saida.decode("utf-8", "replace")


# ----------------------------------------------------------------------------
# Configuração do PostgreSQL
# ----------------------------------------------------------------------------
PARAMETROS_REGISTRADOS = ("server_version", "shared_buffers", "work_mem", "hash_mem_multiplier",
                          "maintenance_work_mem", "effective_cache_size", "max_parallel_workers_per_gather",
                          "max_parallel_maintenance_workers", "max_parallel_workers", "max_worker_processes",
                          "parallel_leader_participation", "random_page_cost", "jit")


def configuracao_esperada(caminho=caminhos.SQL_CONFIGURAR_SERVIDOR, tabelas_sql=caminhos.SQL_CRIAR_TABELAS):
    """({parâmetro: valor} do ALTER SYSTEM do 00_configurar_servidor.sql,
    {tabela: auxiliares} do ALTER TABLE ... SET (parallel_workers = n) do 01_criar_tabelas.sql)."""
    texto = sem_comentarios(caminho.read_text(encoding="utf-8"))
    sistema = {nome: valor for nome, valor in re.findall(r"ALTER SYSTEM SET (\w+) = '?([^';\s]+)'?;", texto)}
    texto = sem_comentarios(tabelas_sql.read_text(encoding="utf-8"))
    tabelas = {t: int(n) for t, n in re.findall(r"ALTER TABLE (\w+)\s+SET \(parallel_workers = (\d+)\);", texto)}
    return sistema, tabelas


def problemas_do_servidor(psql, banco="postgres"):
    """(parâmetros registrados, problemas): os problemas são as diferenças para o
    00_configurar_servidor.sql e um reinício pendente. Não depende das tabelas."""
    lidos = {}
    for linha in psql.sql(banco, "SELECT name, setting, unit, pending_restart FROM pg_settings WHERE name IN ("
                          + ", ".join(f"'{n}'" for n in PARAMETROS_REGISTRADOS) + ") ORDER BY name;",
                          "-tA", "-F", ";").strip().splitlines():
        nome, valor, unidade, pendente = linha.split(";")
        lidos[nome] = (valor, unidade, pendente == "t")
    mostrados = {nome: psql.sql(banco, f"SHOW {nome};", "-tA").strip() for nome in PARAMETROS_REGISTRADOS}
    sistema, _ = configuracao_esperada()
    problemas = [f"{nome} = {mostrados.get(nome)}, esperado {valor}" for nome, valor in sistema.items()
                 if mostrados.get(nome) != valor]
    problemas += [f"{nome}: o valor novo só vale depois de reiniciar o serviço {SERVICO_POSTGRESQL}"
                  for nome, (_, _, pendente) in lidos.items() if pendente]
    return mostrados, problemas


def configuracao_postgresql(psql, banco=caminhos.BANCO_POSTGRESQL):
    """(parâmetros registrados, problemas): os problemas são as diferenças para o
    00_configurar_servidor.sql, um reinício pendente, uma tabela grande sem o
    parallel_workers do 01_criar_tabelas.sql e um banco sem a ordenação C.
    Lista vazia = pronto para medir."""
    mostrados, problemas = problemas_do_servidor(psql, banco)
    mostrados["ordenacao_do_banco"] = psql.sql(
        banco, "SELECT datcollate FROM pg_database WHERE datname = current_database();", "-tA").strip()
    if mostrados["ordenacao_do_banco"] != ORDENACAO:
        problemas.append(f"o banco {banco} tem a ordenação {mostrados['ordenacao_do_banco']}, esperado "
                         f"{ORDENACAO} (rode o 2_criar_banco_postgresql.py, que recria o banco)")
    _, tabelas = configuracao_esperada()
    opcoes = dict(linha.split(";", 1) for linha in psql.sql(
        banco, "SELECT relname, coalesce(array_to_string(reloptions, ','), '') FROM pg_class WHERE relname IN ("
        + ", ".join(f"'{t}'" for t in tabelas) + ");", "-tA", "-F", ";").strip().splitlines() if linha)
    for tabela, auxiliares in tabelas.items():
        if f"parallel_workers={auxiliares}" not in opcoes.get(tabela, ""):
            problemas.append(f"a tabela {tabela} não tem parallel_workers = {auxiliares} "
                             "(rode o 2_criar_banco_postgresql.py, que cria as tabelas com esse valor)")
    return mostrados, problemas


def indices_existentes(psql, banco=caminhos.BANCO_POSTGRESQL):
    """Nomes dos índices criados pelo 03_criar_indices.sql que existem no banco."""
    saida = psql.sql(banco, "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' "
                            "AND indexname LIKE 'ix\\_%' ORDER BY indexname;", "-tA")
    return [linha for linha in saida.splitlines() if linha]


def indices_do_script(caminho=caminhos.SQL_CRIAR_INDICES):
    """[(índice, tabela, método, colunas)] dos CREATE INDEX do 03_criar_indices.sql, na ordem."""
    texto = sem_comentarios(caminho.read_text(encoding="utf-8"))
    return [(nome, tabela, metodo or "btree", colunas.strip()) for nome, tabela, metodo, colunas in re.findall(
        r"CREATE INDEX (\w+) ON (\w+)(?: USING (\w+))? \((.+?)\);", texto)]


# ----------------------------------------------------------------------------
# Execução a frio (exige administrador)
# ----------------------------------------------------------------------------
def eh_administrador():
    """True se o processo roda como administrador (PowerShell aberto com "Executar como administrador")."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def _powershell(comando):
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


class CicloFrio:
    """Antes de cada execução a frio: o serviço do PostgreSQL para (o que esvazia o cache
    dele, o shared_buffers), o RAMMap esvazia a memória de trabalho dos processos e do
    sistema, grava e descarta as páginas modificadas e esvazia a lista de espera, onde o
    Windows guarda os arquivos lidos há pouco. Depois, uma espera para o computador
    voltar ao repouso."""

    def __init__(self, rammap=caminhos.RAMMAP_EXE, servico=SERVICO_POSTGRESQL, espera=5):
        if not Path(rammap).is_file():
            raise ErroTCC(f"não achei o RAMMap em {rammap}")
        self.rammap, self.servico, self.espera = str(rammap), servico, espera

    def postgresql_ligado(self):
        r = _powershell(f"(Get-Service -Name '{self.servico}').Status")
        if r.returncode != 0:
            raise ErroTCC(f"não achei o serviço {self.servico}:\n{r.stderr.strip()}")
        return r.stdout.strip() == "Running"

    def _servico(self, acao):
        r = _powershell(f"{acao}-Service -Name '{self.servico}' -ErrorAction Stop")
        if r.returncode != 0:
            raise ErroTCC(f"não consegui {'parar' if acao == 'Stop' else 'iniciar'} o serviço {self.servico}:\n"
                          f"{r.stderr.strip()}")

    def parar_postgresql(self):
        self._servico("Stop")

    def iniciar_postgresql(self):
        self._servico("Start")

    def esvaziar_cache(self):
        for opcao in OPCOES_RAMMAP:
            r = subprocess.run([self.rammap, "-accepteula", opcao], capture_output=True)
            if r.returncode != 0:
                raise ErroTCC(f"o RAMMap {opcao} terminou com o código {r.returncode}")
        time.sleep(self.espera)


# ----------------------------------------------------------------------------
# Estatísticas
# ----------------------------------------------------------------------------
def estatisticas(tempos):
    """Mediana, média, menor, maior e desvio-padrão (amostral) de uma lista de tempos."""
    return {"mediana": statistics.median(tempos), "media": statistics.fmean(tempos),
            "menor": min(tempos), "maior": max(tempos),
            "desvio_padrao": statistics.stdev(tempos) if len(tempos) > 1 else 0.0}
