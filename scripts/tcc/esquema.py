r"""As 10 tabelas dos dois bancos: o contrato entre o recorte e os bancos.

O recorte grava um CSV por tabela, com estas colunas nesta ordem, e grava por
último o contagens.json. O PostgreSQL e o DuckDB carregam esses mesmos CSVs.

  TABELAS ............. as 10 tabelas, na ordem de carga (as 6 tabelas de
                        códigos primeiro, porque as outras apontam para elas)
  COLUNAS ............. colunas de cada CSV final, na MESMA ordem das tabelas
                        do bancos\postgresql\01_criar_tabelas.sql
  COLUNAS_ETAPA ....... CSVs intermediários dos passos 1 a 4 do recorte. O
                        passo 5 junta empresa + estabelecimento em
                        estabelecimento_empresarial, apaga os dois e reescreve
                        socio.csv sem o cnpj_basico (o vínculo do sócio passa a
                        ser a tabela faz_parte). O estabelecimento_cnae_secundaria.csv
                        já sai do passo 1 no formato final
  ler_tabelas_sql() ... colunas e tipos de cada tabela, lidos do
                        01_criar_tabelas.sql, que define os tipos dos dois bancos
  tipo_duckdb() ....... tipo do DuckDB que guarda o mesmo dado que um tipo do
                        PostgreSQL
  ler_contagens() ..... lê e confere o contagens.json de um recorte
  rotulo_recorte() .... rótulo do recorte no nome das medições (dados_4781400)

O teste testes\test_esquema.py confere COLUNAS contra o 01_criar_tabelas.sql e
o 01_gerar_parquet.sql. Para acrescentar uma coluna: mude aqui, no passo do
recorte que a preenche, nos dois scripts SQL, e rode os testes.
"""
import json
import re

from .erros import ErroTCC

TABELAS_CODIGOS = (
    "natureza_juridica", "qualificacao_socio", "pais", "municipio", "atividade_economica",
    "motivo_situacao_cadastral",
)
TABELAS = (*TABELAS_CODIGOS, "estabelecimento_empresarial", "estabelecimento_cnae_secundaria", "socio", "faz_parte")

COLUNAS = {tabela: ["codigo", "descricao"] for tabela in TABELAS_CODIGOS}
COLUNAS.update({
    "estabelecimento_empresarial": [
        "cnpj_basico", "cnpj_ordem", "cnpj_dv", "identificador_matriz_filial", "razao_social",
        "nome_fantasia", "natureza_juridica", "qualificacao_responsavel", "capital_social",
        "porte_empresa", "ente_federativo_responsavel", "situacao_cadastral",
        "data_situacao_cadastral", "motivo_situacao_cadastral", "data_inicio_atividade",
        "cnae_fiscal_principal", "situacao_especial", "data_situacao_especial",
        "nome_cidade_exterior", "pais", "tipo_logradouro", "logradouro", "numero", "complemento",
        "bairro", "cep", "uf", "municipio", "ddd_1", "telefone_1", "ddd_2", "telefone_2",
        "ddd_fax", "fax", "correio_eletronico",
        "opcao_simples", "data_opcao_simples", "data_exclusao_simples",  # Observação C
        "opcao_mei", "data_opcao_mei", "data_exclusao_mei",
    ],
    # Observação B: uma linha para cada CNAE secundária de cada estabelecimento
    "estabelecimento_cnae_secundaria": ["cnpj_basico", "cnpj_ordem", "codigo_cnae"],
    "socio": [
        "id", "identificador_socio", "nome_socio", "cnpj_cpf_socio", "qualificacao_socio",
        "data_entrada_sociedade", "pais", "representante_legal", "nome_representante",
        "qualificacao_representante_legal", "faixa_etaria",
    ],
    "faz_parte": ["socio_id", "cnpj_basico", "cnpj_ordem"],
})

COLUNAS_ETAPA = {
    "empresa": [
        "cnpj_basico", "razao_social", "natureza_juridica", "qualificacao_responsavel",
        "capital_social", "porte_empresa", "ente_federativo_responsavel",
        "opcao_simples", "data_opcao_simples", "data_exclusao_simples",
        "opcao_mei", "data_opcao_mei", "data_exclusao_mei",
    ],
    "estabelecimento": [
        "cnpj_basico", "cnpj_ordem", "cnpj_dv", "identificador_matriz_filial", "nome_fantasia",
        "situacao_cadastral", "data_situacao_cadastral", "motivo_situacao_cadastral",
        "nome_cidade_exterior", "pais", "data_inicio_atividade", "cnae_fiscal_principal",
        "tipo_logradouro", "logradouro", "numero", "complemento", "bairro", "cep", "uf",
        "municipio", "ddd_1", "telefone_1", "ddd_2", "telefone_2", "ddd_fax", "fax",
        "correio_eletronico", "situacao_especial", "data_situacao_especial",
    ],
    "socio": [
        "id", "cnpj_basico", "identificador_socio", "nome_socio", "cnpj_cpf_socio",
        "qualificacao_socio", "data_entrada_sociedade", "pais", "representante_legal",
        "nome_representante", "qualificacao_representante_legal", "faixa_etaria",
    ],
}

# ----------------------------------------------------------------------------
# Tipos das colunas, lidos do script do PostgreSQL
# ----------------------------------------------------------------------------
PALAVRAS_DE_RESTRICAO = ("CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK")
_COLUNA = re.compile(r"\s*(\w+)\s+(varchar\(\d+\)|numeric\(\d+,\s*\d+\)|\w+)")


def sem_comentarios(texto):
    """Tira os comentários (de -- até o fim da linha) de um script SQL."""
    return "\n".join(linha.split("--", 1)[0] for linha in texto.splitlines())


def ler_tabelas_sql(caminho):
    """{tabela: {coluna: tipo}} dos CREATE TABLE de um script do PostgreSQL, na ordem do script."""
    texto = sem_comentarios(caminho.read_text(encoding="utf-8"))
    tabelas = {}
    for nome, corpo in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", texto, re.S):
        colunas = {}
        for linha in corpo.splitlines():
            m = _COLUNA.match(linha)
            if m and m[1].upper() not in PALAVRAS_DE_RESTRICAO:
                colunas[m[1]] = m[2].replace(" ", "")
        tabelas[nome] = colunas
    return tabelas


def tipo_duckdb(tipo_pg):
    """Tipo do DuckDB que guarda o mesmo dado que o tipo do PostgreSQL (None se não houver)."""
    if tipo_pg == "text" or tipo_pg.startswith("varchar"):
        return "VARCHAR"
    decimal = re.fullmatch(r"numeric\((\d+),(\d+)\)", tipo_pg)
    if decimal:
        return f"DECIMAL({decimal[1]},{decimal[2]})"
    return {"smallint": "SMALLINT", "integer": "INTEGER", "date": "DATE", "boolean": "BOOLEAN"}.get(tipo_pg)


# ----------------------------------------------------------------------------
# contagens.json: o recibo de que o recorte terminou
# ----------------------------------------------------------------------------
ARQUIVO_CONTAGENS = "contagens.json"


def ler_contagens(pasta):
    """Lê o contagens.json de um recorte e confere que ele tem as 10 tabelas.

    O recorte grava esse arquivo por último. Se ele não existe, a geração não
    terminou, e nenhum banco deve ser criado com esses CSVs."""
    arquivo = pasta / ARQUIVO_CONTAGENS
    if not arquivo.is_file():
        raise ErroTCC(f"{arquivo} não existe. Rode o 1_gerar_recorte.py até o fim antes de criar os bancos.")
    contagens = json.loads(arquivo.read_text(encoding="utf-8"))
    tabelas = contagens.get("tabelas", {})
    if set(tabelas) != set(TABELAS):
        raise ErroTCC(f"as tabelas do {arquivo} não são as 10 tabelas dos bancos "
                      f"({', '.join(sorted(tabelas))}). O recorte é de outra versão?")
    return contagens


def prefixos_cnae(contagens):
    """Os CNAEs do recorte (códigos ou prefixos), só os que são números de até 7 dígitos."""
    return [p for p in contagens.get("cnae", []) if re.fullmatch(r"\d{1,7}", p)]


def rotulo_recorte(contagens):
    """Rótulo do recorte no nome dos arquivos de medição: dados_4781400 (dados_47 para a
    divisão 47; _teste no fim para um teste com --limite). Vem do contagens.json, e não
    do nome da pasta, para a medição dizer de qual recorte ela é em qualquer pasta."""
    cnaes = "_".join(p for p in contagens.get("cnae", []) if re.fullmatch(r"\w+", p)) or "sem_cnae"
    return f"dados_{cnaes}{'_teste' if contagens.get('limite') else ''}"
