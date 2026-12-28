"""Passo 5: Estabelecimento Empresarial (estabelecimento + empresa + SIMPLES) e faz_parte.

Junta cada estabelecimento com a empresa dele numa linha só, a entidade
Estabelecimento Empresarial do diagrama, e liga cada sócio aos estabelecimentos
da empresa dele (faz_parte, o relacionamento N:N "faz parte"). Os dados da
empresa se repetem em cada estabelecimento dela no recorte.

Também roda sozinho (1_gerar_recorte.py --so-juntar), sobre os CSVs
intermediários de uma geração anterior, sem reler o zip.
"""
import csv
import mmap
import time
from array import array
from bisect import bisect_left
from operator import itemgetter

from ..esquema import COLUNAS, COLUNAS_ETAPA
from ..formato import numero
from .erros import ErroRecorte
from .saida import escritor


class IndiceEmpresas:
    """Acha o registro de uma empresa no empresa.csv sem carregar o arquivo na memória.

    Guarda só onde cada registro começa (~16 bytes por empresa) e lê o registro
    do arquivo mapeado em memória (mmap) quando precisa. O empresa.csv sai quase
    todo ordenado por cnpj_basico (é a ordem dos arquivos Empresas da Receita),
    então a busca é binária, dentro de cada trecho ordenado. CNPJs alfanuméricos
    ficam num dicionário à parte."""

    def __init__(self, caminho):
        self.inicios = array("Q")   # onde começa cada registro; o último valor é o fim do arquivo
        self.chaves = array("I")    # cnpj_basico numérico, na ordem do arquivo
        self.posicoes = array("I")  # número do registro de cada chave numérica
        self.trechos = []           # (início, fim) de cada trecho ordenado de self.chaves
        self.alfa = {}              # cnpj_basico alfanumérico -> número do registro
        self.arquivo = open(caminho, "rb")
        cabecalho = self.arquivo.readline()
        if cabecalho.decode("utf-8").rstrip("\r\n").split(",") != COLUNAS_ETAPA["empresa"]:
            self.arquivo.close()
            raise ErroRecorte(f"cabeçalho inesperado em {caminho}")
        deslocamento, aberto, anterior, inicio_trecho = len(cabecalho), False, -1, 0
        for linha in self.arquivo:
            if not aberto:  # começo de um registro
                registro = len(self.inicios)
                self.inicios.append(deslocamento)
                chave = linha[:linha.index(b",")]
                if chave.isdigit():
                    n = int(chave)
                    if n <= anterior:  # acabou um trecho ordenado
                        self.trechos.append((inicio_trecho, len(self.chaves)))
                        inicio_trecho = len(self.chaves)
                    self.chaves.append(n)
                    self.posicoes.append(registro)
                    anterior = n
                else:
                    self.alfa[chave.decode("utf-8")] = registro
            # número ímpar de aspas: o registro continua na linha seguinte
            # (quebra de linha dentro de um campo entre aspas)
            if linha.count(b'"') % 2:
                aberto = not aberto
            deslocamento += len(linha)
        self.inicios.append(deslocamento)
        if len(self.chaves) > inicio_trecho:
            self.trechos.append((inicio_trecho, len(self.chaves)))
        if len(self.trechos) > 64:  # arquivo fora da ordem esperada: ordena o índice
            pares = sorted(zip(self.chaves, self.posicoes))
            self.chaves = array("I", (c for c, _ in pares))
            self.posicoes = array("I", (p for _, p in pares))
            self.trechos = [(0, len(self.chaves))]
            del pares
        self.mapa = mmap.mmap(self.arquivo.fileno(), 0, access=mmap.ACCESS_READ)

    def __len__(self):
        return len(self.inicios) - 1

    def posicao(self, cnpj):
        """Número do registro da empresa (cnpj_basico em texto), ou None."""
        if cnpj.isascii() and cnpj.isdigit():
            n = int(cnpj)
            for inicio, fim in self.trechos:
                j = bisect_left(self.chaves, n, inicio, fim)
                if j < fim and self.chaves[j] == n:
                    return self.posicoes[j]
            return None
        return self.alfa.get(cnpj)

    def campos(self, registro):
        """Campos do registro, na ordem de COLUNAS_ETAPA['empresa']."""
        texto = self.mapa[self.inicios[registro]:self.inicios[registro + 1]].decode("utf-8")
        if texto.endswith("\n"):
            texto = texto[:-1]
        if '"' not in texto:
            return texto.split(",")
        return next(csv.reader([texto]))

    def fechar(self):
        self.mapa.close()
        self.arquivo.close()


def agrupar_socios(entrada, saida, empresas):
    """Reescreve o socio.csv sem o cnpj_basico e agrupa os ids dos sócios por empresa.

    Devolve (inicio, ids): os sócios da empresa de registro p são
    ids[inicio[p]:inicio[p + 1]]. Ordenação por contagem, em arrays compactos."""
    dono, ids = array("I"), array("I")
    with open(entrada, encoding="utf-8", newline="") as f_in, \
            open(saida, "w", encoding="utf-8", newline="", buffering=1 << 20) as f_out:
        leitor, w = csv.reader(f_in), csv.writer(f_out, lineterminator="\n")
        if next(leitor) != COLUNAS_ETAPA["socio"]:
            raise ErroRecorte(f"{entrada} não é o socio.csv intermediário (com cnpj_basico)")
        w.writerow(COLUNAS["socio"])
        for linha in leitor:
            p = empresas.posicao(linha[1])
            if p is None:
                raise ErroRecorte(f"o sócio {linha[0]} é de uma empresa ({linha[1]}) que não está no empresa.csv")
            dono.append(p)
            ids.append(int(linha[0]))
            w.writerow([linha[0], *linha[2:]])
    inicio = array("I", [0]) * (len(empresas) + 1)
    for p in dono:
        inicio[p + 1] += 1
    for p in range(len(empresas)):
        inicio[p + 1] += inicio[p]
    cursor = array("I", inicio)
    agrupados = array("I", [0]) * len(ids)
    for p, socio_id in zip(dono, ids):
        agrupados[cursor[p]] = socio_id
        cursor[p] += 1
    return inicio, agrupados


# posições das colunas finais dentro de [colunas do estabelecimento + colunas da empresa]
_COLUNAS_JUNTAS = COLUNAS_ETAPA["estabelecimento"] + COLUNAS_ETAPA["empresa"]
_PEGAR_COLUNAS = itemgetter(*(_COLUNAS_JUNTAS.index(c) for c in COLUNAS["estabelecimento_empresarial"]))


def passo_juntar(pasta, estat):
    """Passo 5: junta estabelecimento + empresa (com o SIMPLES) numa linha só e
    monta o faz_parte. No fim apaga empresa.csv e estabelecimento.csv, que eram
    intermediários.

    Os três arquivos novos são gravados com extensão .tmp e só trocam de nome
    depois que tudo terminou; se der erro no meio, os intermediários continuam
    intactos e dá para rodar --so-juntar de novo."""
    inicio = time.perf_counter()
    arq_empresa, arq_estab, arq_socio = (pasta / f"{t}.csv" for t in ("empresa", "estabelecimento", "socio"))
    temporarios = {t: pasta / f"{t}.tmp" for t in ("estabelecimento_empresarial", "faz_parte", "socio")}
    empresas = IndiceEmpresas(arq_empresa)
    print(f"  índice de {numero(len(empresas))} empresas ({len(empresas.trechos)} trecho(s) ordenado(s)) "
          f"{time.perf_counter() - inicio:7.1f}s", flush=True)
    try:
        socios_inicio, socios_ids = agrupar_socios(arq_socio, temporarios["socio"], empresas)
        print(f"  {numero(len(socios_ids))} sócios agrupados por empresa {time.perf_counter() - inicio:7.1f}s",
              flush=True)
        com_estabelecimento = bytearray(len(empresas))
        linhas = vinculos = 0
        with open(arq_estab, encoding="utf-8", newline="") as f_estab, \
                escritor(temporarios["estabelecimento_empresarial"],
                         COLUNAS["estabelecimento_empresarial"], atomico=False) as w_est, \
                escritor(temporarios["faz_parte"], COLUNAS["faz_parte"], atomico=False) as w_fp:
            leitor = csv.reader(f_estab)
            if next(leitor) != COLUNAS_ETAPA["estabelecimento"]:
                raise ErroRecorte(f"cabeçalho inesperado em {arq_estab}")
            for est in leitor:
                p = empresas.posicao(est[0])
                if p is None:
                    raise ErroRecorte(f"o estabelecimento {est[0]}/{est[1]} não tem empresa no empresa.csv")
                emp = empresas.campos(p)
                if emp[0] != est[0]:
                    raise ErroRecorte(f"erro interno: a busca do CNPJ {est[0]} devolveu a empresa {emp[0]}")
                w_est.writerow(_PEGAR_COLUNAS(est + emp))
                primeiro, ultimo = socios_inicio[p], socios_inicio[p + 1]
                for socio_id in socios_ids[primeiro:ultimo]:
                    w_fp.writerow((socio_id, est[0], est[1]))
                vinculos += ultimo - primeiro
                com_estabelecimento[p] = 1
                linhas += 1
                if linhas % 1_000_000 == 0:
                    print(f"  {numero(linhas):>11} estabelecimentos {time.perf_counter() - inicio:7.1f}s", flush=True)
    except BaseException:
        for temporario in temporarios.values():
            temporario.unlink(missing_ok=True)
        raise
    finally:
        empresas.fechar()
    for tabela, temporario in temporarios.items():
        temporario.replace(pasta / f"{tabela}.csv")
    arq_empresa.unlink()
    arq_estab.unlink()
    estat["empresa"] = len(empresas)
    estat["empresas_sem_estabelecimento"] = com_estabelecimento.count(0)
    estat["estabelecimento_empresarial"] = linhas
    estat["socio"] = len(socios_ids)
    estat["faz_parte"] = vinculos
    print(f"  {numero(linhas)} linhas em estabelecimento_empresarial, {numero(vinculos)} em faz_parte "
          f"{time.perf_counter() - inicio:7.1f}s", flush=True)
