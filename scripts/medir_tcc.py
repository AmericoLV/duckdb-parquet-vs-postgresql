r"""
TCC - Sessão de medição
=======================

Faz, numa sessão só, todas as medições do TCC, com o turbo do processador
desligado, a mesma configuração do começo ao fim e o mesmo padrão na construção
da base e nas consultas: em cada banco, 1 execução a frio e 20 a quente, depois
de 1 execução de aquecimento.

  1. desliga o turbo e a edição rápida da janela (que pausaria o script num clique)
  2. aplica ao PostgreSQL a configuração da sessão, com a mesma memória e o mesmo
     paralelismo do DuckDB (bancos\postgresql\00_configurar_servidor.sql), reinicia
     o serviço e cria o banco com a ordenação C, que compara os textos byte a byte,
     como o DuckDB (um banco com outra ordenação é apagado e criado de novo)
  3. construção a frio: PostgreSQL e depois DuckDB, cada uma depois do ciclo a frio
     (parar o serviço do PostgreSQL, esvaziar o cache do Windows com o RAMMap e,
     no PostgreSQL, iniciar o serviço)
  4. construção a quente: 21 construções seguidas do DuckDB e depois do PostgreSQL
  5. etapa 4: confere que os dois bancos têm os mesmos dados
  6. etapa 5: índices das consultas e conferência da configuração
  7. etapa 6: conferência dos resultados e consultas a quente e a frio
  8. religa o turbo e deixa o serviço do PostgreSQL como estava

Cada construção do PostgreSQL grava os tempos (tempos_carga_...) e a diferença
entre as estatísticas do servidor lidas antes e depois da carga
(estatisticas_carga_...) em medicoes\postgresql; cada construção do DuckDB grava
as suas medições em medicoes\duckdb. O índice das construções, uma linha por
construção, vai para medicoes\construcao. As consultas gravam em medicoes\consultas.

Precisa de um PowerShell aberto como administrador. Leva cerca de 1 hora e 15
minutos, mais da metade nas 22 construções do PostgreSQL. Se parar no meio,
continue do passo que falhou com --a-partir-de.
"""
import argparse
import csv
import getpass
import os
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_duckdb, banco_postgresql, caminhos, sessao  # noqa: E402
from tcc import consultas as cq  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ler_contagens, rotulo_recorte  # noqa: E402
from tcc.medicao import gravar_csv, memoria_livre_mb, nome_medicao  # noqa: E402

PASSOS = ("construcao_frio", "construcao_quente", "conferencia", "indices", "consultas_conferir",
          "consultas_quente", "consultas_frio")
PASTA_SCRIPTS = Path(__file__).resolve().parent


def aviso(texto):
    print(f"\n[{datetime.now():%H:%M:%S}] {texto}", flush=True)


def total_da_medicao(caminho):
    """Segundos da linha "total" de um arquivo de tempos da etapa 2 ou da etapa 3."""
    with open(caminho, encoding="utf-8", newline="") as f:
        for linha in csv.reader(f):
            if linha and linha[0] == "total":
                return float(linha[1])
    raise ErroTCC(f"{caminho.name} não tem a linha total")


class Indice:
    """Índice das construções: uma linha por construção, gravada assim que ela termina."""
    CAMPOS = ["banco", "modo", "execucao", "inicio", "segundos", "memoria_livre_antes_mb", "arquivo"]

    def __init__(self, base):
        self.caminho = base.with_suffix(".csv")
        gravar_csv(self.caminho, self.CAMPOS, [])

    def anotar(self, banco, modo, execucao, inicio, arquivo, livre):
        segundos = total_da_medicao(arquivo)
        with open(self.caminho, "a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerow(
                [banco, modo, execucao, f"{inicio:%H:%M:%S}", f"{segundos:.2f}",
                 "" if livre is None else f"{livre:.0f}", arquivo.name])
        return segundos


class Sessao:
    def __init__(self, args, psql, ciclo, rotulo):
        self.args, self.psql, self.ciclo, self.rotulo = args, psql, ciclo, rotulo
        self.banco = caminhos.BANCO_POSTGRESQL
        self.indice = None

    # ------------------------------------------------------------ serviço
    def ligar(self):
        if not self.ciclo.postgresql_ligado():
            self.ciclo.iniciar_postgresql()
        sessao.esperar_postgresql(self.psql)

    def ciclo_frio(self, banco):
        """Antes de uma execução a frio: para o serviço, esvazia o cache do Windows e, no
        PostgreSQL, inicia o serviço de novo e espera, como na medição a frio das consultas."""
        if self.ciclo.postgresql_ligado():
            self.ciclo.parar_postgresql()
        self.ciclo.esvaziar_cache()
        if banco == "postgresql":
            self.ciclo.iniciar_postgresql()
            time.sleep(self.ciclo.espera)
            sessao.esperar_postgresql(self.psql)

    # ------------------------------------------------------------ construção
    def construir_postgresql(self):
        antes = sessao.estatisticas_servidor(self.psql, self.banco)
        livre_antes = memoria_livre_mb()
        inicio = datetime.now()
        arquivo = banco_postgresql.criar(caminhos.RECORTE, self.psql, self.banco)
        livre_depois = memoria_livre_mb()
        time.sleep(2)   # deixa os processos do servidor publicarem as estatísticas da carga
        depois = sessao.estatisticas_servidor(self.psql, self.banco)
        tabelas, tamanho = sessao.estatisticas_tabelas(self.psql, self.banco)
        gravar_csv(arquivo.with_name(arquivo.name.replace("tempos_carga_", "estatisticas_carga_", 1)),
                   ["grupo", "item", "medida", "valor", "fonte"],
                   sessao.linhas_estatisticas(antes, depois, tabelas, tamanho, self.banco, livre_antes,
                                              livre_depois))
        return inicio, arquivo, livre_antes

    def construir_duckdb(self):
        livre = memoria_livre_mb()
        inicio = datetime.now()
        arquivo = banco_duckdb.criar(caminhos.RECORTE, caminhos.RAIZ, caminhos.DUCKDB_EXE)
        return inicio, arquivo, livre

    def construir(self, banco, modo, execucao):
        inicio, arquivo, livre = self.construir_postgresql() if banco == "postgresql" else self.construir_duckdb()
        segundos = self.indice.anotar(banco, modo, execucao, inicio, arquivo, livre)
        print(f"  => {banco}, {modo}, execução {execucao}: {segundos:.1f} s", flush=True)
        return segundos

    def preparar_construcao(self):
        aviso(f"PostgreSQL com a configuração da sessão ({caminhos.SQL_CONFIGURAR_SERVIDOR.name}) "
              "e reinício do serviço")
        self.ligar()
        configuracao = sessao.configurar_sessao(self.psql, self.ciclo)
        print("  " + "  ".join(f"{k}={v}" for k, v in configuracao.items()), flush=True)
        print(f"  {banco_postgresql.preparar_banco(self.psql, self.banco)}", flush=True)
        sessao.estatisticas_servidor(self.psql, self.banco)   # confere já no início a leitura das estatísticas
        inicio = datetime.now()
        base = nome_medicao(caminhos.MEDICOES_CONSTRUCAO, "construcao", inicio, self.rotulo)
        self.indice = Indice(base)
        with open(base.with_name(base.name + "_ambiente.txt"), "x", encoding="utf-8") as f:
            f.write(f"Construção da base na sessão de medição: {inicio:%d/%m/%Y %H:%M}\n")
            f.write(f"Computador: {platform.platform()}, {os.cpu_count()} processadores lógicos\n")
            f.write(f"Turbo do processador (modo de aumento de desempenho): {sessao.descrever_turbo()}\n")
            livre = memoria_livre_mb()
            f.write(f"Memória livre no início: {'não medida' if livre is None else f'{livre:.0f} MB'}\n\n")
            f.write(f"PostgreSQL: {self.psql.versao()} (banco {self.banco}, ordenação "
                    f"{self.psql.ordenacao_do_banco(self.banco)}), configuração do "
                    f"{caminhos.SQL_CONFIGURAR_SERVIDOR.name}:\n  "
                    + "  ".join(f"{k}={v}" for k, v in configuracao.items() if k != "server_version") + "\n")
            versao = subprocess.run([str(caminhos.DUCKDB_EXE), "-version"], capture_output=True,
                                    text=True).stdout.strip()
            f.write(f"DuckDB: {versao}, com os SET do {caminhos.SQL_GERAR_PARQUET.name}\n\n")
            f.write(f"A frio: antes da construção, parar o serviço {cq.SERVICO_POSTGRESQL}, RAMMap "
                    + " ".join(cq.OPCOES_RAMMAP) + f", espera de {self.ciclo.espera} s e, no PostgreSQL, iniciar o "
                    f"serviço e esperar mais {self.ciclo.espera} s; no DuckDB, o serviço fica parado.\n")
            f.write(f"A quente: {self.args.execucoes + 1} construções seguidas de cada banco; a execução 0 é o "
                    "aquecimento e fica fora das estatísticas. Primeiro o DuckDB, com o serviço do PostgreSQL "
                    "ligado e sem consultas, depois o PostgreSQL.\n")
        print(f"  índice das construções: {self.indice.caminho}", flush=True)

    def construcao_frio(self):
        for banco in ("postgresql", "duckdb"):
            aviso(f"Construção a frio: {banco}")
            self.ciclo_frio(banco)
            self.construir(banco, "frio", 1)

    def construcao_quente(self):
        self.ligar()
        n = self.args.execucoes + 1
        for banco in ("duckdb", "postgresql"):
            tempos = []
            for execucao in range(n):
                previsao = ""
                if tempos:
                    fim = datetime.fromtimestamp(time.time() + (n - execucao) * sum(tempos) / len(tempos))
                    previsao = f"; este banco termina por volta das {fim:%H:%M}"
                aviso(f"Construção a quente: {banco}, execução {execucao} de {n - 1}"
                      + (" (aquecimento)" if execucao == 0 else "") + previsao)
                inicio = time.time()
                self.construir(banco, "quente", execucao)
                tempos.append(time.time() - inicio)

    # ------------------------------------------------------------ etapas 4 a 6
    def rodar(self, script, *opcoes):
        aviso(f"{script} {' '.join(opcoes)}")
        return subprocess.run([sys.executable, "-B", str(PASTA_SCRIPTS / script), *opcoes]).returncode

    def conferencia(self):
        self.ligar()
        if self.rodar("4_conferir_bancos.py") != 0:
            raise ErroTCC("a etapa 4 encontrou diferenças entre os dois bancos")

    def indices(self):
        self.ligar()
        codigo = self.rodar("5_preparar_consultas_postgresql.py")
        if codigo == 2:
            aviso("Reinício do serviço para a configuração das consultas valer")
            sessao.reiniciar_postgresql(self.psql, self.ciclo)
        elif codigo != 0:
            raise ErroTCC("a etapa 5 falhou")
        _, problemas = cq.configuracao_postgresql(self.psql, self.banco)
        if problemas:
            raise ErroTCC("o PostgreSQL não ficou pronto para as consultas:\n  " + "\n  ".join(problemas))

    def _consultas(self):
        return ["--consultas", self.args.consultas] if self.args.consultas else []

    def consultas_conferir(self):
        self.ligar()
        if self.rodar("6_medir_consultas.py", "--modo", "conferir", *self._consultas()) != 0:
            raise ErroTCC("a conferência dos resultados das consultas encontrou diferenças")

    def consultas_quente(self):
        self.ligar()
        if self.rodar("6_medir_consultas.py", "--modo", "quente", "--execucoes", str(self.args.execucoes),
                      *self._consultas()) != 0:
            raise ErroTCC("a medição das consultas a quente falhou")

    def consultas_frio(self):
        if self.rodar("6_medir_consultas.py", "--modo", "frio", *self._consultas()) != 0:
            raise ErroTCC("a medição das consultas a frio falhou")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sessão de medição do TCC: construção e consultas, a frio e a quente, "
                                             "com o turbo desligado.")
    ap.add_argument("--execucoes", type=int, default=20,
                    help="execuções medidas a quente, na construção e nas consultas (padrão: 20)")
    ap.add_argument("--consultas", help="só estas consultas, separadas por vírgula (padrão: as 25)")
    ap.add_argument("--a-partir-de", choices=PASSOS, default=PASSOS[0],
                    help="continua a partir deste passo, se a sessão parou no meio")
    ap.add_argument("--usuario", default="postgres")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", type=int, default=5432)
    ap.add_argument("--psql", help="caminho do psql.exe (padrão: procura no PATH e em C:\\Program Files\\PostgreSQL)")
    args = ap.parse_args(argv)

    inicio = datetime.now()
    passo_atual = None
    try:
        if args.execucoes < 1:
            raise ErroTCC("--execucoes deve ser pelo menos 1")
        if not cq.eh_administrador():
            raise ErroTCC("a sessão precisa de um PowerShell aberto como administrador (para parar e iniciar o "
                          "serviço do PostgreSQL, usar o RAMMap e mudar o turbo)")
        rotulo = rotulo_recorte(ler_contagens(caminhos.RECORTE))
        if not caminhos.DUCKDB_EXE.is_file():
            raise ErroTCC(f"não achei o DuckDB em {caminhos.DUCKDB_EXE}")
        ciclo = cq.CicloFrio(caminhos.RAMMAP_EXE)
        if not banco_postgresql.senha_no_ambiente():
            # Fica só neste processo e nos que ele abre (etapas 4 a 6); não é gravada em lugar nenhum
            os.environ["PGPASSWORD"] = getpass.getpass(f"Senha do usuário {args.usuario} no PostgreSQL: ")
        psql = banco_postgresql.Psql(banco_postgresql.achar_psql(args.psql), args.host, args.porta, args.usuario)
        estava_ligado = ciclo.postgresql_ligado()
        s = Sessao(args, psql, ciclo, rotulo)
        passos = PASSOS[PASSOS.index(args.a_partir_de):]
        print(f"Sessão de medição do TCC: {', '.join(passos)}", flush=True)
        with sessao.EdicaoRapidaDesligada(), sessao.TurboDesligado():
            try:
                passo_atual = passos[0]
                if passos[0].startswith("construcao"):
                    s.preparar_construcao()
                for passo in passos:
                    passo_atual = passo
                    getattr(s, passo)()
                passo_atual = None
            finally:
                if estava_ligado:
                    s.ligar()
                elif ciclo.postgresql_ligado():
                    ciclo.parar_postgresql()
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        if passo_atual:
            print(f"A sessão parou no passo {passo_atual}. Para continuar dele:\n"
                  f"  & $py medir_tcc.py --a-partir-de {passo_atual}", file=sys.stderr)
        return 1
    aviso(f"Sessão concluída: de {inicio:%H:%M} a {datetime.now():%H:%M}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
