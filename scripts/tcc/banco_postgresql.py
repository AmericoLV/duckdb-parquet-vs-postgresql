r"""Banco PostgreSQL: acesso pelo psql e criação do banco a partir do recorte (etapa 2).

Usa o psql que vem instalado com o PostgreSQL, então não precisa instalar nada
no Python. A senha nunca é gravada: vem da variável PGPASSWORD (ou do arquivo
indicado em PGPASSFILE) ou é pedida no terminal, e só é repassada ao psql.

  achar_psql() ...... caminho do psql.exe (PATH ou C:\Program Files\PostgreSQL)
  Psql .............. roda um comando no servidor, parando no primeiro erro
  criar() ........... a etapa inteira, chamada pelo 2_criar_banco_postgresql.py

  ordenacao_do_banco() ordenação dos textos (LC_COLLATE) de um banco existente
  preparar_banco() .. cria o banco com a ordenação C, ou o recria se ele tiver outra

Passos do criar(). Os passos 1 a 5 são cronometrados, porque o tempo de carga
também é uma medida da comparação. Cada carga grava um arquivo novo em
medicoes\postgresql, sem apagar os anteriores.
  1. cria o banco, se não existir, com a codificação UTF8 e a ordenação C
     (LC_COLLATE 'C'), que compara os textos byte a byte, como o DuckDB; um
     banco com outra ordenação é apagado e criado de novo
  2. roda o 01_criar_tabelas.sql, que APAGA e recria as 10 tabelas
  3. carrega cada CSV na sua tabela (\copy do psql)
  4. roda o 02_criar_chaves.sql (chaves primárias e estrangeiras)
  5. VACUUM ANALYZE: gera as estatísticas do otimizador; sem elas, as primeiras
     consultas medidas ficariam distorcidas
  6. fora do cronômetro, confere as linhas de cada tabela com o contagens.json
     e que todo estabelecimento tem o CNAE do recorte como principal
"""
import csv
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

from . import caminhos
from .erros import ErroTCC
from .esquema import TABELAS, ler_contagens, prefixos_cnae, rotulo_recorte
from .formato import numero
from .medicao import gravar_csv, nome_medicao

_NOME_BANCO = re.compile(r"[a-z_][a-z0-9_]{0,62}")

# Ordenação dos textos do banco. Com a ordenação de instalação do Windows
# (Portuguese_Brazil.1252), o PostgreSQL compara os textos pelas regras do
# português; com a C, compara byte a byte, como o DuckDB, cuja ordenação padrão
# é a binária. A classificação dos caracteres (LC_CTYPE) continua a de instalação.
ORDENACAO = "C"


def validar_nome_banco(nome):
    """O nome entra em comandos SQL; por isso só letras minúsculas, números e _."""
    if not _NOME_BANCO.fullmatch(nome or ""):
        raise ErroTCC(f"nome de banco inválido: {nome!r}. Use só letras minúsculas, números e _")
    return nome


def achar_psql(indicado=None):
    """psql.exe: o indicado, o do PATH ou o da versão mais nova em C:\\Program Files\\PostgreSQL."""
    if indicado:
        if not Path(indicado).is_file():
            raise ErroTCC(f"não achei o psql em {indicado}")
        return str(indicado)
    no_path = shutil.which("psql")
    if no_path:
        return no_path
    instalados = sorted(Path(r"C:\Program Files\PostgreSQL").glob("*/bin/psql.exe"),
                        key=lambda p: int(p.parent.parent.name) if p.parent.parent.name.isdigit() else 0)
    if instalados:
        return str(instalados[-1])
    raise ErroTCC('não achei o psql. Indique o caminho com --psql "C:\\Program Files\\PostgreSQL\\17\\bin\\psql.exe"')


def senha_no_ambiente():
    """True se a senha já vem do ambiente (PGPASSWORD ou PGPASSFILE) e não precisa ser pedida."""
    return "PGPASSWORD" in os.environ or "PGPASSFILE" in os.environ


class Psql:
    """Roda o psql com parada no primeiro erro e mensagens em UTF-8.

    O SQL vai sempre pela entrada padrão, em UTF-8. Pela linha de comando (-c),
    o Windows converteria os acentos para a página de código local, e o
    servidor recusaria o comando ("sequência de bytes inválida para UTF8")."""

    def __init__(self, psql, host="localhost", porta=5432, usuario="postgres", senha=None):
        self.descricao = f"{host}:{porta}"
        self.exe, self.host, self.porta, self.usuario = psql, host, porta, usuario   # o pgbench usa os mesmos
        self.base = [psql, "-X", "-q", "-w", "-v", "ON_ERROR_STOP=1",
                     "-h", host, "-p", str(porta), "-U", usuario]
        self.env = dict(os.environ, PGCLIENTENCODING="UTF8", PGOPTIONS="-c client_min_messages=warning")
        if senha is not None:
            self.env["PGPASSWORD"] = senha

    def sql(self, banco, comandos, *opcoes):
        """Roda um ou mais comandos (SQL ou do psql, como \\copy) no banco e devolve a saída.

        opcoes são opções de saída do psql, como "-tA" (só os valores) ou "--csv"."""
        r = subprocess.run([*self.base, "-d", banco, *opcoes, "-f", "-"], input=comandos, env=self.env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            resumo = " ".join(comandos.split())[:120]
            raise ErroTCC(f"o psql recusou o comando ({resumo}):\n{r.stderr.strip()}")
        return r.stdout

    def script(self, banco, caminho):
        """Roda um arquivo .sql, lido em UTF-8 (com ou sem BOM)."""
        return self.sql(banco, caminho.read_text(encoding="utf-8-sig"))

    def banco_existe(self, banco):
        validar_nome_banco(banco)
        return self.sql("postgres", f"SELECT 1 FROM pg_database WHERE datname = '{banco}';", "-tA").strip() == "1"

    def ordenacao_do_banco(self, banco):
        """LC_COLLATE do banco (por exemplo, 'C' ou 'Portuguese_Brazil.1252'), ou None se ele não existir."""
        validar_nome_banco(banco)
        saida = self.sql("postgres", f"SELECT datcollate FROM pg_database WHERE datname = '{banco}';", "-tA")
        return saida.strip() or None

    def versao(self, banco="postgres"):
        return self.sql(banco, "SHOW server_version;", "-tA").strip()


def comando_copy(tabela, arquivo):
    """\\copy de um CSV do recorte, com as colunas na ordem do cabeçalho do arquivo."""
    caminho = arquivo.resolve().as_posix()
    if not caminho.isascii():
        # O psql do Windows abre o arquivo pela página de código local: um acento no caminho falharia.
        raise ErroTCC(f"o caminho {caminho} tem acento ou outro caractere especial, e o psql não consegue "
                      "abrir o arquivo. Mova a pasta do TCC para um caminho só com letras sem acento.")
    with open(arquivo, encoding="utf-8", newline="") as f:
        colunas = next(csv.reader(f))
    caminho_sql = caminho.replace("'", "''")
    return (f"\\copy {tabela} ({', '.join(colunas)}) FROM '{caminho_sql}' "
            "WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')")


def comando_criar_banco(banco):
    """CREATE DATABASE com a codificação UTF8 e a ordenação C. O template0 é exigido pelo
    PostgreSQL para criar um banco com uma ordenação diferente da de instalação."""
    validar_nome_banco(banco)
    return f"CREATE DATABASE {banco} ENCODING 'UTF8' LC_COLLATE '{ORDENACAO}' TEMPLATE template0;"


def preparar_banco(psql, banco):
    """Deixa o banco pronto para a carga, com a ordenação C, e diz o que fez.

    Se o banco não existe, cria. Se existe com outra ordenação, APAGA e cria de novo,
    porque a ordenação de um banco não muda depois de criado; todo o conteúdo dele
    (tabelas, índices e extensões) é refeito pelas etapas 2 e 5. O DROP DATABASE
    falha se houver outra conexão aberta no banco, como a do pgAdmin."""
    atual = psql.ordenacao_do_banco(banco)
    if atual == ORDENACAO:
        return f"o banco {banco} já tem a ordenação {ORDENACAO}"
    if atual is not None:
        try:
            psql.sql("postgres", f"DROP DATABASE {banco};")
        except ErroTCC as erro:
            raise ErroTCC(f"não consegui apagar o banco {banco} para recriá-lo com a ordenação {ORDENACAO}. "
                          f"Feche as outras conexões com ele (pgAdmin, psql) e rode de novo.\n{erro}") from None
    psql.sql("postgres", comando_criar_banco(banco))
    if psql.ordenacao_do_banco(banco) != ORDENACAO:
        raise ErroTCC(f"o banco {banco} foi criado, mas não ficou com a ordenação {ORDENACAO}")
    return (f"banco {banco} criado com a ordenação {ORDENACAO}" if atual is None else
            f"banco {banco} recriado com a ordenação {ORDENACAO} (tinha {atual})")


def criar(pasta_dados, psql, banco=caminhos.BANCO_POSTGRESQL, pasta_medicoes=caminhos.MEDICOES_POSTGRESQL):
    """Cria (ou recria) o banco com os CSVs de pasta_dados e confere o resultado.

    Devolve o arquivo de medições. Se a conferência não bater, levanta ErroTCC
    depois de gravar as medições."""
    validar_nome_banco(banco)
    esperado = ler_contagens(pasta_dados)
    for sql in (caminhos.SQL_CRIAR_TABELAS, caminhos.SQL_CRIAR_CHAVES):
        if not sql.is_file():
            raise ErroTCC(f"não achei {sql}")
    faltando = [t for t in TABELAS if not (pasta_dados / f"{t}.csv").is_file()]
    if faltando:
        raise ErroTCC(f"faltam CSVs em {pasta_dados}: {', '.join(faltando)}")
    if not pasta_dados.resolve().as_posix().isascii():
        # Conferido antes de apagar as tabelas: o \copy do psql falharia nesse caminho (veja comando_copy).
        raise ErroTCC(f"o caminho {pasta_dados.resolve()} tem acento ou outro caractere especial, e o psql não "
                      "consegue abrir os CSVs. Mova a pasta do TCC para um caminho só com letras sem acento.")
    if esperado.get("limite"):
        print(f"ATENÇÃO: estes CSVs são um TESTE (só {esperado['limite']} linhas por arquivo da Receita).")

    tempos = []
    inicio_carga = datetime.now()
    print(f"Carga dos CSVs de {pasta_dados} no banco {banco} ({psql.descricao})")

    def cronometrar(etapa, funcao):
        print(f"  {etapa} ...", end=" ", flush=True)
        inicio = time.perf_counter()
        funcao()
        segundos = time.perf_counter() - inicio
        tempos.append((etapa, segundos))
        print(f"{segundos:.1f}s", flush=True)

    if psql.ordenacao_do_banco(banco) != ORDENACAO:
        cronometrar(f"criar o banco {banco}", lambda: print(preparar_banco(psql, banco), end=" "))
    cronometrar("01_criar_tabelas.sql", lambda: psql.script(banco, caminhos.SQL_CRIAR_TABELAS))
    for tabela in TABELAS:
        arquivo = pasta_dados / f"{tabela}.csv"
        cronometrar(f"carga {tabela}", lambda: psql.sql(banco, comando_copy(tabela, arquivo)))
    cronometrar("02_criar_chaves.sql", lambda: psql.script(banco, caminhos.SQL_CRIAR_CHAVES))
    cronometrar("VACUUM ANALYZE", lambda: psql.sql(banco, "VACUUM ANALYZE;"))
    total = sum(segundos for _, segundos in tempos)

    arquivo_tempos = nome_medicao(pasta_medicoes, "tempos_carga", inicio_carga,
                                  rotulo_recorte(esperado)).with_suffix(".csv")
    gravar_csv(arquivo_tempos, ["etapa", "segundos"],
               [*((etapa, f"{segundos:.2f}") for etapa, segundos in tempos), ("total", f"{total:.2f}")])

    # Conferência, fora do cronômetro
    problemas = []
    consulta = " UNION ALL ".join(
        f"SELECT '{t}', count(*), pg_total_relation_size('{t}') FROM {t}" for t in TABELAS) + ";"
    print("\nConferência (linhas no banco x linhas do recorte)")
    for linha in psql.sql(banco, consulta, "-tA", "-F", ";").strip().splitlines():
        tabela, linhas, tamanho = linha.split(";")
        previsto = esperado["tabelas"].get(tabela)
        situacao = "ok" if int(linhas) == previsto else f"DIFERENTE (esperado {numero(previsto)})"
        if situacao != "ok":
            problemas.append(f"{tabela}: {numero(int(linhas))} linhas no banco, {numero(previsto)} no recorte")
        print(f"  {tabela:34} {numero(int(linhas)):>12} {situacao:>24}  {numero(int(tamanho) / 2 ** 20):>9} MB")
    tamanho_banco = psql.sql(banco, "SELECT pg_size_pretty(pg_database_size(current_database()));", "-tA").strip()
    print(f"\nTamanho do banco: {tamanho_banco}   tempo total da carga: {total / 60:.1f} min")

    prefixos = prefixos_cnae(esperado)
    if prefixos:
        lista = "ARRAY[" + ", ".join(f"'{p}%'" for p in prefixos) + "]"
        sem_cnae = psql.sql(banco, f"""
            SELECT count(*) FROM estabelecimento_empresarial e
            WHERE NOT lpad(e.cnae_fiscal_principal::text, 7, '0') LIKE ANY ({lista});""", "-tA").strip()
        if sem_cnae != "0":
            problemas.append(f"{sem_cnae} estabelecimentos sem o CNAE do recorte como principal")
        print(f"Estabelecimentos sem o CNAE {', '.join(prefixos)} como principal: {sem_cnae}")

    print(f"Tempos gravados em {arquivo_tempos}")
    if problemas:
        raise ErroTCC("a conferência da carga não bateu:\n  " + "\n  ".join(problemas))
    print("Carga concluída: as 10 tabelas conferem com o recorte.")
    return arquivo_tempos
