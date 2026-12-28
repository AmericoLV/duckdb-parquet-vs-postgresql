r"""Sessão de medição do TCC: o que vale para todas as medições e não pertence a uma etapa só.

  modo_turbo() e definir_turbo() .. leem e mudam o modo de aumento de desempenho do
                                    processador (o turbo) no plano de energia atual
  TurboDesligado .................. desliga o turbo durante um bloco e, no fim, volta o
                                    valor original, mesmo se houver erro
  EdicaoRapidaDesligada ........... desliga a edição rápida da janela do console: com
                                    ela, um clique na janela pausaria o script
  estatisticas_servidor() ......... contadores acumulados de leitura e gravação do
                                    PostgreSQL (pg_stat_io, pg_stat_wal, pg_stat_database
                                    e pg_stat_checkpointer), lidos antes e depois de cada carga
  estatisticas_tabelas() .......... tamanho e leituras de cada tabela depois da carga
  linhas_estatisticas() ........... a diferença entre as duas leituras e o estado das
                                    tabelas, no formato dos arquivos estatisticas_carga
  esperar_postgresql() ............ espera o servidor aceitar conexões
  reiniciar_postgresql() .......... para e inicia o serviço (exige administrador)
  configurar_sessao() ............. aplica ao PostgreSQL a configuração da sessão, a
                                    mesma da construção da base e das consultas
                                    (00_configurar_servidor.sql), e reinicia o serviço

Com o turbo ligado, o processador passa da frequência nominal em cargas curtas e a
reduz quando a carga se prolonga. Assim, as execuções isoladas, como as a frio,
rodariam numa frequência maior que as execuções seguidas, como as a quente. Com o
turbo desligado, todas rodam na frequência nominal.
"""
import ctypes
import re
import subprocess
import sys
import time
from decimal import Decimal

from . import caminhos
from . import consultas as cq
from .erros import ErroTCC
from .esquema import TABELAS

# Opção de energia "Modo de aumento de desempenho do processador" (PERFBOOSTMODE)
NOMES_TURBO = {0: "Desabilitado", 1: "Habilitado", 2: "Agressivo", 3: "Habilitado para eficiência",
               4: "Eficiência agressiva", 5: "Agressivo em garantida", 6: "Agressivo e eficiente em garantida"}
_HEXADECIMAL = re.compile(r"0x([0-9a-fA-F]+)")


# ----------------------------------------------------------------------------
# Turbo do processador
# ----------------------------------------------------------------------------
def _powercfg(*argumentos):
    r = subprocess.run(["powercfg", *argumentos], capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise ErroTCC(f"o powercfg recusou {' '.join(argumentos)}:\n{(r.stderr or r.stdout).strip()}")
    return r.stdout


def ler_modo_turbo(saida):
    """(na tomada, na bateria) a partir da saída do powercfg /qh SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE.

    Os dois últimos números hexadecimais da saída são os valores atuais, primeiro na
    tomada (corrente alternada) e depois na bateria, em qualquer idioma do Windows."""
    valores = [int(v, 16) for v in _HEXADECIMAL.findall(saida)]
    if len(valores) < 2:
        raise ErroTCC("não consegui ler no powercfg o modo de aumento de desempenho do processador")
    return valores[-2], valores[-1]


def modo_turbo():
    """(na tomada, na bateria): o modo de aumento de desempenho atual; 0 = turbo desligado."""
    return ler_modo_turbo(_powercfg("/qh", "SCHEME_CURRENT", "SUB_PROCESSOR", "PERFBOOSTMODE"))


def descrever_turbo(modo=None):
    """Texto para os arquivos _ambiente: o modo na tomada e na bateria."""
    try:
        tomada, bateria = modo_turbo() if modo is None else modo
    except (ErroTCC, OSError):
        return "não lido"
    return (f"na tomada {tomada} ({NOMES_TURBO.get(tomada, '?')}), "
            f"na bateria {bateria} ({NOMES_TURBO.get(bateria, '?')})")


def definir_turbo(tomada, bateria):
    _powercfg("/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PERFBOOSTMODE", str(tomada))
    _powercfg("/setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PERFBOOSTMODE", str(bateria))
    _powercfg("/setactive", "SCHEME_CURRENT")
    if modo_turbo() != (tomada, bateria):
        raise ErroTCC(f"o modo de aumento de desempenho não ficou em {tomada} e {bateria}")


class TurboDesligado:
    """with TurboDesligado(): ... desliga o turbo e, no fim do bloco, volta o valor original."""

    def __enter__(self):
        self.original = modo_turbo()
        definir_turbo(0, 0)
        print(f"Turbo do processador desligado (estava {descrever_turbo(self.original)}).", flush=True)
        return self

    def __exit__(self, *_):
        try:
            definir_turbo(*self.original)
            print(f"Turbo do processador religado: {descrever_turbo()}.", flush=True)
        except ErroTCC as erro:
            print(f"\nATENÇÃO: não consegui religar o turbo ({erro}). Para religar, rode:\n"
                  f"  powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE {self.original[0]}\n"
                  f"  powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE {self.original[1]}\n"
                  "  powercfg /setactive SCHEME_CURRENT", file=sys.stderr)
        return False


# ----------------------------------------------------------------------------
# Edição rápida da janela do console
# ----------------------------------------------------------------------------
class EdicaoRapidaDesligada:
    """Desliga a edição rápida da janela do console enquanto o bloco roda.

    Com ela ligada, um clique dentro da janela começa uma seleção de texto (o título
    passa a começar com "Selecionar"), e o Windows pausa o programa na próxima vez que
    ele escreve na tela, até a seleção acabar. Fora de um console, não faz nada."""
    EDICAO_RAPIDA, OPCOES_ESTENDIDAS = 0x0040, 0x0080

    def __enter__(self):
        self.modo = None
        if sys.platform != "win32":
            return self
        from ctypes import wintypes
        self._k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._k32.GetStdHandle.restype = wintypes.HANDLE
        self._k32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        self._k32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self._entrada = self._k32.GetStdHandle(-10)   # STD_INPUT_HANDLE
        modo = wintypes.DWORD()
        if self._entrada and self._k32.GetConsoleMode(self._entrada, ctypes.byref(modo)):
            self.modo = modo.value
            self._k32.SetConsoleMode(self._entrada, (modo.value & ~self.EDICAO_RAPIDA) | self.OPCOES_ESTENDIDAS)
        return self

    def __exit__(self, *_):
        if self.modo is not None:
            self._k32.SetConsoleMode(self._entrada, self.modo)
        return False


# ----------------------------------------------------------------------------
# Estatísticas do servidor PostgreSQL na construção
# ----------------------------------------------------------------------------
def _linhas(psql, banco, sql):
    return [linha.split(";") for linha in psql.sql(banco, sql, "-tA", "-F", ";").strip().splitlines() if linha]


def estatisticas_servidor(psql, banco):
    """{(grupo, item, medida): valor} dos contadores acumulados do servidor, para a
    diferença entre a leitura antes e a leitura depois de uma carga."""
    valores = {}
    for item, lidos, gravados, estendidos in _linhas(psql, banco, """
            SELECT backend_type || '/' || object || '/' || context,
                   coalesce(reads, 0) * op_bytes, coalesce(writes, 0) * op_bytes, coalesce(extends, 0) * op_bytes
            FROM pg_stat_io;"""):
        valores[("processo", item, "lidos_bytes")] = int(lidos)
        valores[("processo", item, "gravados_bytes")] = int(gravados)
        valores[("processo", item, "estendidos_bytes")] = int(estendidos)
    (wal,), = _linhas(psql, banco, "SELECT wal_bytes FROM pg_stat_wal;")
    valores[("servidor", "", "wal_bytes")] = int(Decimal(wal))
    (temp_bytes, temp_arquivos), = _linhas(psql, banco, "SELECT temp_bytes, temp_files FROM pg_stat_database "
                                                        f"WHERE datname = '{banco}';")
    valores[("servidor", "", "temporarios_bytes")] = int(temp_bytes)
    valores[("servidor", "", "temporarios_arquivos")] = int(temp_arquivos)
    (por_tempo, pedidos), = _linhas(psql, banco, "SELECT num_timed, num_requested FROM pg_stat_checkpointer;")
    valores[("servidor", "", "checkpoints_por_tempo")] = int(por_tempo)
    valores[("servidor", "", "checkpoints_pedidos")] = int(pedidos)
    return valores


def estatisticas_tabelas(psql, banco):
    """({tabela: {medida: valor}}, tamanho do banco em bytes) depois da carga. As tabelas
    são recriadas a cada carga, então os contadores delas contam só esta carga."""
    nomes = ", ".join(f"'{t}'" for t in TABELAS)
    tabelas = {}
    for nome, tabela, indices, total, lidas, achadas, sequenciais, por_indice in _linhas(psql, banco, f"""
            SELECT c.relname, pg_table_size(c.oid), pg_indexes_size(c.oid), pg_total_relation_size(c.oid),
                   coalesce(io.heap_blks_read, 0), coalesce(io.heap_blks_hit, 0),
                   coalesce(st.seq_scan, 0), coalesce(st.idx_scan, 0)
            FROM pg_class c
            JOIN pg_statio_user_tables io ON io.relid = c.oid
            JOIN pg_stat_user_tables st ON st.relid = c.oid
            WHERE c.relname IN ({nomes});"""):
        tabelas[nome] = {"tabela_bytes": int(tabela), "indices_bytes": int(indices), "total_bytes": int(total),
                         "paginas_lidas": int(lidas), "paginas_achadas_no_cache": int(achadas),
                         "leituras_sequenciais": int(sequenciais), "buscas_por_indice": int(por_indice)}
    (tamanho,), = _linhas(psql, banco, "SELECT pg_database_size(current_database());")
    return tabelas, int(tamanho)


_FONTE_TABELA = {"tabela_bytes": "pg_table_size", "indices_bytes": "pg_indexes_size",
                 "total_bytes": "pg_total_relation_size",
                 "paginas_lidas": "pg_statio_user_tables: heap_blks_read (páginas de 8 kB)",
                 "paginas_achadas_no_cache": "pg_statio_user_tables: heap_blks_hit",
                 "leituras_sequenciais": "pg_stat_user_tables: seq_scan",
                 "buscas_por_indice": "pg_stat_user_tables: idx_scan"}
_FONTE_PROCESSO = {"lidos_bytes": "reads", "gravados_bytes": "writes", "estendidos_bytes": "extends"}


def linhas_estatisticas(antes, depois, tabelas, tamanho_banco, banco, livre_antes=None, livre_depois=None):
    """Linhas [grupo, item, medida, valor, fonte] do arquivo estatisticas_carga: a diferença
    entre as duas leituras do servidor, a memória livre e o estado das tabelas e do banco."""
    delta = {chave: depois.get(chave, 0) - antes.get(chave, 0) for chave in depois}
    processos = sorted({item for grupo, item, _ in delta if grupo == "processo"})
    soma = {medida: sum(delta.get(("processo", item, medida), 0) for item in processos) for medida in _FONTE_PROCESSO}
    linhas = [
        ["servidor", "", "lidos_bytes", soma["lidos_bytes"], "pg_stat_io: reads x op_bytes, todos os processos"],
        ["servidor", "", "gravados_bytes", soma["gravados_bytes"], "pg_stat_io: writes x op_bytes, todos os processos"],
        ["servidor", "", "estendidos_bytes", soma["estendidos_bytes"],
         "pg_stat_io: extends x op_bytes (arquivos aumentados no COPY)"],
        ["servidor", "", "wal_bytes", delta[("servidor", "", "wal_bytes")], "pg_stat_wal: wal_bytes"],
        ["servidor", "", "temporarios_bytes", delta[("servidor", "", "temporarios_bytes")],
         f"pg_stat_database ({banco}): temp_bytes"],
        ["servidor", "", "temporarios_arquivos", delta[("servidor", "", "temporarios_arquivos")],
         f"pg_stat_database ({banco}): temp_files"],
        ["servidor", "", "checkpoints_por_tempo", delta[("servidor", "", "checkpoints_por_tempo")],
         "pg_stat_checkpointer: num_timed"],
        ["servidor", "", "checkpoints_pedidos", delta[("servidor", "", "checkpoints_pedidos")],
         "pg_stat_checkpointer: num_requested"],
    ]
    if livre_antes is not None:
        linhas.append(["computador", "", "memoria_livre_antes_mb", f"{livre_antes:.1f}",
                       "memória física livre logo antes da etapa 2"])
    if livre_depois is not None:
        linhas.append(["computador", "", "memoria_livre_depois_mb", f"{livre_depois:.1f}",
                       "memória física livre logo depois da etapa 2"])
    for item in processos:
        for medida, contador in _FONTE_PROCESSO.items():
            valor = delta.get(("processo", item, medida), 0)
            if valor:
                linhas.append(["processo", item, medida, valor, f"pg_stat_io: {contador} x op_bytes"])
    for t in TABELAS:
        for medida, fonte in _FONTE_TABELA.items():
            linhas.append(["tabela", t, medida, tabelas[t][medida], fonte])
    linhas.append(["banco", banco, "tamanho_bytes", tamanho_banco, "pg_database_size"])
    return linhas


# ----------------------------------------------------------------------------
# Serviço e configuração do PostgreSQL
# ----------------------------------------------------------------------------
def esperar_postgresql(psql, limite=60):
    """Espera o servidor aceitar conexões, até limite segundos."""
    fim = time.monotonic() + limite
    while True:
        try:
            psql.sql("postgres", "SELECT 1;", "-tA")
            return
        except ErroTCC:
            if time.monotonic() > fim:
                raise ErroTCC(f"o PostgreSQL não aceitou conexões em {limite} s depois de iniciado") from None
            time.sleep(1)


def reiniciar_postgresql(psql, ciclo):
    """Para (se estiver ligado) e inicia o serviço do PostgreSQL; ciclo é um consultas.CicloFrio."""
    if ciclo.postgresql_ligado():
        ciclo.parar_postgresql()
    ciclo.iniciar_postgresql()
    esperar_postgresql(psql)


def configurar_sessao(psql, ciclo):
    """Aplica ao PostgreSQL a configuração da sessão de medição: volta à configuração de
    instalação (ALTER SYSTEM RESET ALL), roda o 00_configurar_servidor.sql, reinicia o
    serviço e confere os parâmetros. Devolve {parâmetro: valor}."""
    psql.sql("postgres", "ALTER SYSTEM RESET ALL;")
    psql.script("postgres", caminhos.SQL_CONFIGURAR_SERVIDOR)
    reiniciar_postgresql(psql, ciclo)
    mostrados, problemas = cq.problemas_do_servidor(psql)
    if problemas:
        raise ErroTCC(f"depois do reinício, o PostgreSQL não ficou com a configuração do "
                      f"{caminhos.SQL_CONFIGURAR_SERVIDOR.name}:\n  " + "\n  ".join(problemas))
    return mostrados
