r"""Configuração do recorte: CNAE padrão, domínios e arquivos da Receita.

Para mudar o comportamento sem mexer na lógica, este é o lugar:
  CNAE_PADRAO ........... CNAE usado quando o --cnae não é informado
  domínios .............. valores aceitos nas colunas com regra CHECK. Precisam
                          ser iguais aos do bancos\postgresql\01_criar_tabelas.sql;
                          o teste testes\test_esquema.py confere.
  ARQUIVOS_DE_CODIGOS ... arquivo da Receita -> tabela de códigos do banco
Os caminhos (onde fica o zip, onde gravar os CSVs) ficam em tcc\caminhos.py.
"""
from .. import caminhos
from .erros import ErroRecorte

NOME_ZIP = caminhos.ZIP_RECEITA.name
CNAE_PADRAO = caminhos.CNAE_DO_RECORTE   # 4781-4/00: comércio varejista de artigos do vestuário e acessórios
SEM_DESCRICAO = "CÓDIGO SEM DESCRIÇÃO NA TABELA DA RECEITA"

# Maior valor de cada tipo inteiro do banco
SMALLINT_MAX = 32767
INTEGER_MAX = 2147483647

# Domínios das regras CHECK, conforme o dicionário de dados da Receita
MATRIZ_FILIAL = (1, 2)        # 1 = matriz, 2 = filial
SITUACOES = (1, 2, 3, 4, 8)   # 01 = nula, 2 = ativa, 3 = suspensa, 4 = inapta, 08 = baixada
PORTES = (0, 1, 3, 5)         # 00 = não informado, 01 = microempresa, 03 = pequeno porte, 05 = demais
TIPOS_SOCIO = (1, 2, 3)       # 1 = pessoa jurídica, 2 = pessoa física, 3 = estrangeiro
FAIXAS_ETARIAS = range(10)    # 0 = não se aplica, 1 = 0 a 12 anos ... 9 = mais de 80 anos
NOME_SITUACAO = {"1": "nula", "2": "ativa", "3": "suspensa", "4": "inapta", "8": "baixada", "": "sem situação"}

# País do sócio. No arquivo Socios, a Receita só preenche o país do sócio de
# origem estrangeira: no sócio pessoa jurídica ou física do Brasil o campo vem
# vazio. Nesse caso o recorte grava o código do Brasil, para todo sócio ter país.
# O sócio estrangeiro (identificador 3) sem país continua nulo.
PAIS_BRASIL = "105"                  # 105 = BRASIL na tabela de países da Receita
SOCIOS_DO_BRASIL = ("1", "2")        # identificador_socio: 1 = pessoa jurídica, 2 = pessoa física

# País do estabelecimento. No arquivo Estabelecimentos, o país também vem vazio
# na maior parte dos estabelecimentos do Brasil. Nesse caso o recorte grava o
# 105; o estabelecimento no exterior (UF EX, município 9707) sem país continua nulo.
UF_EXTERIOR = "EX"
MUNICIPIO_EXTERIOR = "9707"          # 9707 = EXTERIOR na tabela de municípios da Receita

# Arquivo da Receita -> tabela de códigos do banco (as de esquema.TABELAS_CODIGOS, na mesma ordem)
ARQUIVOS_DE_CODIGOS = {
    "Naturezas": "natureza_juridica",
    "Qualificacoes": "qualificacao_socio",
    "Paises": "pais",
    "Municipios": "municipio",
    "Cnaes": "atividade_economica",
    "Motivos": "motivo_situacao_cadastral",
}

# Todos os arquivos da Receita que a geração lê (conferidos antes de começar)
ARQUIVOS_RECEITA = ("Estabelecimentos", "Simples", "Empresas", "Socios", *ARQUIVOS_DE_CODIGOS)


def localizar_zip(indicado=None):
    """Caminho do zip da Receita.

    Usa o --zip, se foi indicado. Senão, dados\\origem\\Base de Dados.zip. Se a
    pasta foi renomeada, procura um único "Base de Dados.zip" dentro da pasta do
    TCC, até duas subpastas abaixo."""
    if indicado is not None:
        if not indicado.is_file():
            raise ErroRecorte(f"não achei o zip da Receita em {indicado}")
        return indicado
    if caminhos.ZIP_RECEITA.is_file():
        return caminhos.ZIP_RECEITA
    raiz = caminhos.RAIZ
    candidatos = [raiz / NOME_ZIP, *raiz.glob(f"*/{NOME_ZIP}"), *raiz.glob(f"*/*/{NOME_ZIP}")]
    achados = [p for p in candidatos if p.is_file()]
    if len(achados) == 1:
        return achados[0]
    if not achados:
        raise ErroRecorte(f"não achei o {NOME_ZIP} (esperado em {caminhos.ZIP_RECEITA}); "
                          "indique o caminho com --zip")
    lista = ", ".join(str(p) for p in achados)
    raise ErroRecorte(f"achei mais de um {NOME_ZIP} ({lista}); indique qual usar com --zip")
