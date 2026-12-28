r"""
TCC - Etapa 6: medição das consultas
====================================

Mede o tempo de resposta das consultas de consultas\ (C01 a C25) nos dois
bancos, com o mesmo texto SQL, 2 GB de memória e 8 linhas de execução em cada
um. Os resultados vão para medicoes\consultas. Rode antes a etapa 5.

  --modo quente (padrão)
      Em cada banco, cada consulta roda 21 vezes seguidas: a primeira só aquece,
      trazendo os dados para a memória, e as outras 20 são medidas. No
      PostgreSQL, pelo pgbench; no DuckDB, por um processo do duckdb.exe com
      .timer. Os bancos são medidos um de cada vez, primeiro o DuckDB. Não
      precisa de administrador.
  --modo frio
      Cada consulta roda 1 vez em cada banco, a frio. Antes de cada execução, o
      serviço do PostgreSQL para, o RAMMap (ferramentas\RAMMap64.exe) esvazia o
      cache do Windows e o serviço volta. Enquanto o DuckDB é medido, o
      PostgreSQL fica parado. Precisa de um PowerShell aberto como administrador.
  --modo conferir
      Confere que os dois bancos devolvem o mesmo resultado em cada consulta
      (número de linhas e soma de verificação) e grava o plano executado por
      cada banco (EXPLAIN ANALYZE). Não mede tempo.

Com as 25 consultas, o modo quente leva cerca de 12 minutos (2 no DuckDB e 10 no
PostgreSQL); o conferir, cerca de 3; o frio, cerca de 11. Nas medições do TCC, este
script roda dentro da sessão de medição (medir_tcc.py), com o turbo do processador
desligado; o _ambiente.txt de cada medição registra o modo do turbo.
"""
import argparse
import getpass
import os
import platform
import subprocess
import sys
import time
from datetime import datetime

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import banco_postgresql, caminhos, sessao  # noqa: E402
from tcc import consultas as cq  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ler_contagens, rotulo_recorte  # noqa: E402
from tcc.formato import numero  # noqa: E402
from tcc.medicao import gravar_csv, memoria_livre_mb, nome_medicao  # noqa: E402

BANCOS = {"ambos": ("duckdb", "postgresql"), "duckdb": ("duckdb",), "postgresql": ("postgresql",)}


def _ms(segundos):
    return f"{numero(segundos * 1000, 1)} ms"


def _mb(valor):
    return "" if valor is None else f"{valor:.0f}"


def _ambiente(arquivo, titulo, inicio, bancos, pgbench, psql, extra=()):
    """Grava o _ambiente.txt de uma medição: versões, configuração e memória livre."""
    with open(arquivo, "x", encoding="utf-8") as f:
        f.write(f"{titulo}: {inicio:%d/%m/%Y %H:%M} a {datetime.now():%H:%M}\n")
        f.write(f"Computador: {platform.platform()}, {os.cpu_count()} processadores lógicos\n")
        f.write(f"Turbo do processador (modo de aumento de desempenho): {sessao.descrever_turbo()}\n")
        livre = memoria_livre_mb()
        f.write(f"Memória livre ao terminar: {_mb(livre) or 'não medida'} MB\n")
        if "duckdb" in bancos:
            versao = subprocess.run([str(caminhos.DUCKDB_EXE), "-version"], capture_output=True,
                                    text=True).stdout.strip()
            config = cq.configuracao_duckdb()
            f.write(f"\nDuckDB: {versao} ({caminhos.DUCKDB_EXE.name}, banco aberto só para leitura)\n")
            f.write("  " + "  ".join(f"{k}={v}" for k, v in config.items()) + "\n")
            f.write("  comandos antes das consultas: " + " ".join(cq.PREAMBULO_DUCKDB) + "\n")
        if "postgresql" in bancos:
            mostrados, problemas = cq.configuracao_postgresql(psql)
            f.write(f"\nPostgreSQL: {mostrados['server_version']} (banco {caminhos.BANCO_POSTGRESQL})\n")
            f.write("  " + "  ".join(f"{k}={v}" for k, v in mostrados.items() if k != "server_version") + "\n")
            f.write(f"  {pgbench.versao()}\n")
            f.write("  comando: " + " ".join(pgbench.comando(cq.Consulta("Cnn", "", caminhos.PASTA_CONSULTAS
                                                                        / "Cnn.sql", ""), "N", "<log>/Cnn"))
                    + "\n")
            f.write(f"  índices das consultas no banco: {len(cq.indices_existentes(psql))}\n")
            if problemas:
                f.write("  ATENÇÃO: " + "; ".join(problemas) + "\n")
        for linha in extra:
            f.write(linha + "\n")


def conferir_postgresql_pronto(psql):
    _, problemas = cq.configuracao_postgresql(psql)
    esperados = [nome for nome, *_ in cq.indices_do_script()]
    faltando = sorted(set(esperados) - set(cq.indices_existentes(psql)))
    if faltando:
        problemas.append(f"faltam {len(faltando)} índices do 03_criar_indices.sql: {', '.join(faltando)}")
    if problemas:
        raise ErroTCC("o PostgreSQL não está pronto para as consultas (rode o 5_preparar_consultas_postgresql.py "
                      "e reinicie o serviço, se ele pedir):\n  " + "\n  ".join(problemas))


def medir_quente(lista, bancos, execucoes, pgbench, psql, rotulo):
    inicio_geral = datetime.now()
    gravados = []
    for banco in bancos:
        inicio = datetime.now()
        base = nome_medicao(caminhos.MEDICOES_CONSULTAS, f"quente_{banco}", inicio, rotulo)
        pasta_log = base.with_name(base.name + "_pgbench")
        print(f"\n{banco}: {len(lista)} consultas, 1 execução de aquecimento e {execucoes} medidas cada")
        linhas, resumo = [], []
        for c in lista:
            livre = memoria_livre_mb()
            print(f"  {c.id} {c.titulo[:52]:52} ...", end=" ", flush=True)
            tempos = (pgbench.medir(c, execucoes + 1, pasta_log) if banco == "postgresql"
                      else cq.medir_duckdb(c, execucoes + 1))
            est = cq.estatisticas(tempos[1:])
            print(f"mediana {_ms(est['mediana'])} (de {_ms(est['menor'])} a {_ms(est['maior'])})", flush=True)
            linhas += [[c.id, i, f"{t:.6f}"] for i, t in enumerate(tempos)]
            resumo.append([c.id, c.titulo, execucoes, *(f"{est[k]:.6f}" for k in
                                                         ("mediana", "media", "menor", "maior", "desvio_padrao")),
                           f"{tempos[0]:.6f}", _mb(livre)])
        gravar_csv(base.with_suffix(".csv"), ["consulta", "execucao", "segundos"], linhas)
        gravar_csv(base.with_name(base.name + "_resumo.csv"),
                   ["consulta", "titulo", "execucoes", "mediana_s", "media_s", "menor_s", "maior_s",
                    "desvio_padrao_s", "aquecimento_s", "memoria_livre_antes_mb"], resumo)
        _ambiente(base.with_name(base.name + "_ambiente.txt"), f"Consultas a quente no {banco}", inicio, (banco,),
                  pgbench, psql, [f"\nExecução 0 de cada consulta = aquecimento (fora das estatísticas); "
                                  f"execuções 1 a {execucoes} = medidas."])
        gravados.append(base.with_suffix(".csv"))
    print(f"\nMedição a quente de {inicio_geral:%H:%M} a {datetime.now():%H:%M}. Arquivos:")
    for arquivo in gravados:
        print(f"  {arquivo} (e _resumo.csv, _ambiente.txt)")


def medir_frio(lista, bancos, pgbench, psql, rotulo, rammap):
    if not cq.eh_administrador():
        raise ErroTCC("o modo frio precisa de um PowerShell aberto como administrador (para parar o serviço do "
                      "PostgreSQL e usar o RAMMap)")
    ciclo = cq.CicloFrio(rammap)
    estava_ligado = ciclo.postgresql_ligado()

    def ligar():
        if not ciclo.postgresql_ligado():
            ciclo.iniciar_postgresql()
            time.sleep(ciclo.espera)

    inicio = datetime.now()
    base = nome_medicao(caminhos.MEDICOES_CONSULTAS, "frio", inicio, rotulo)
    pasta_log = base.with_name(base.name + "_pgbench")
    linhas = []
    try:
        if "postgresql" in bancos:
            ligar()
            conferir_postgresql_pronto(psql)
        # Primeiro o PostgreSQL; depois o DuckDB, com o PostgreSQL parado, para cada banco ser medido sozinho
        for banco in [b for b in ("postgresql", "duckdb") if b in bancos]:
            print(f"\n{banco}: {len(lista)} consultas, 1 execução a frio cada")
            for c in lista:
                print(f"  {c.id} {c.titulo[:52]:52} ...", end=" ", flush=True)
                if ciclo.postgresql_ligado():
                    ciclo.parar_postgresql()
                ciclo.esvaziar_cache()
                if banco == "postgresql":
                    ligar()
                livre = memoria_livre_mb()
                hora = datetime.now()
                tempo = (pgbench.medir(c, 1, pasta_log) if banco == "postgresql" else cq.medir_duckdb(c, 1))[0]
                linhas.append([banco, c.id, f"{tempo:.6f}", _mb(livre), f"{hora:%H:%M:%S}"])
                print(_ms(tempo), flush=True)
        if "postgresql" in bancos:
            ligar()   # para registrar a configuração do servidor no _ambiente.txt
        _ambiente(base.with_name(base.name + "_ambiente.txt"), "Consultas a frio", inicio, bancos, pgbench, psql,
                  [f"\nCiclo antes de cada execução: parar o serviço {cq.SERVICO_POSTGRESQL}; RAMMap "
                   + " ".join(cq.OPCOES_RAMMAP) + f"; espera de {ciclo.espera} s; no PostgreSQL, iniciar o "
                   f"serviço e esperar mais {ciclo.espera} s."])
    finally:
        if linhas:
            gravar_csv(base.with_suffix(".csv"), ["banco", "consulta", "segundos", "memoria_livre_antes_mb", "hora"],
                       linhas)
        # Deixa o serviço como estava antes da medição
        if estava_ligado:
            ligar()
        elif ciclo.postgresql_ligado():
            ciclo.parar_postgresql()
    print(f"\nMedição a frio gravada em {base.with_suffix('.csv')} (e _ambiente.txt)")


def conferir(lista, bancos, psql, rotulo):
    inicio = datetime.now()
    base = nome_medicao(caminhos.MEDICOES_CONSULTAS, "conferencia_resultados", inicio, rotulo)
    linhas, planos = [], {b: [] for b in bancos}
    iguais = 0
    print(f"Conferência dos resultados e planos ({', '.join(bancos)})")
    for c in lista:
        digitais = {}
        if "postgresql" in bancos:
            digitais["postgresql"] = cq.digital_postgresql(psql, c)
            planos["postgresql"].append(f"=== {c.id} {c.titulo}\n{cq.plano_postgresql(psql, c)}")
        if "duckdb" in bancos:
            digitais["duckdb"] = cq.digital_duckdb(c)
            planos["duckdb"].append(f"=== {c.id} {c.titulo}\n{cq.plano_duckdb(c)}")
        valores = list(digitais.values())
        situacao = ("igual" if valores[0] == valores[-1] else "DIFERENTE") if len(valores) == 2 else "só um banco"
        iguais += situacao == "igual"
        linhas.append([c.id, c.titulo, *(x for b in ("postgresql", "duckdb") for x in digitais.get(b, ("", ""))),
                       situacao])
        print(f"  {c.id} {c.titulo[:52]:52} {numero(valores[0][0]):>10} linhas  {situacao}", flush=True)
    gravar_csv(base.with_suffix(".csv"), ["consulta", "titulo", "linhas_postgresql", "soma_postgresql",
                                          "linhas_duckdb", "soma_duckdb", "situacao"], linhas)
    for banco, textos in planos.items():
        with open(base.with_name(f"planos_{banco}_{inicio:%Y-%m-%d_%H%M}_{rotulo}.txt"), "x", encoding="utf-8") as f:
            f.write("\n\n".join(textos))
    print(f"\nGravado em {base.with_suffix('.csv')} e nos arquivos planos_...")
    if len(bancos) == 2:
        print(f"{iguais} de {len(lista)} consultas com o mesmo resultado nos dois bancos.")
        return iguais == len(lista)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etapa 6: mede as consultas nos dois bancos.")
    ap.add_argument("--modo", choices=("quente", "frio", "conferir"), default="quente")
    ap.add_argument("--banco", choices=tuple(BANCOS), default="ambos", help="banco medido (padrão: os dois)")
    ap.add_argument("--consultas", help="só estas consultas, separadas por vírgula (ex.: C01,C13)")
    ap.add_argument("--execucoes", type=int, default=20, help="execuções medidas a quente (padrão: 20)")
    ap.add_argument("--usuario", default="postgres")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", type=int, default=5432)
    ap.add_argument("--psql", help="caminho do psql.exe (padrão: procura no PATH e em C:\\Program Files\\PostgreSQL)")
    ap.add_argument("--pgbench", help="caminho do pgbench.exe (padrão: o da pasta do psql.exe)")
    ap.add_argument("--rammap", default=str(caminhos.RAMMAP_EXE), help="caminho do RAMMap64.exe (modo frio)")
    args = ap.parse_args(argv)

    try:
        if args.execucoes < 1:
            raise ErroTCC("--execucoes deve ser pelo menos 1")
        lista = cq.ler_consultas(escolhidas=[c.strip().upper() for c in args.consultas.split(",")]
                                 if args.consultas else None)
        bancos = BANCOS[args.banco]
        rotulo = rotulo_recorte(ler_contagens(caminhos.RECORTE))
        if not caminhos.BANCO_DUCKDB.is_file():
            raise ErroTCC(f"não achei o banco DuckDB em {caminhos.BANCO_DUCKDB}. Rode o 3_criar_banco_duckdb.py antes.")
        psql = pgbench = None
        if "postgresql" in bancos:
            senha = None if banco_postgresql.senha_no_ambiente() else \
                getpass.getpass(f"Senha do usuário {args.usuario} no PostgreSQL: ")
            psql = banco_postgresql.Psql(banco_postgresql.achar_psql(args.psql), args.host, args.porta,
                                         args.usuario, senha)
            pgbench = cq.Pgbench(cq.achar_pgbench(args.pgbench, psql.exe), psql)
        if args.modo == "quente":
            if psql:
                conferir_postgresql_pronto(psql)
            medir_quente(lista, bancos, args.execucoes, pgbench, psql, rotulo)
        elif args.modo == "frio":
            medir_frio(lista, bancos, pgbench, psql, rotulo, args.rammap)
        elif not conferir(lista, bancos, psql, rotulo):
            return 1
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
