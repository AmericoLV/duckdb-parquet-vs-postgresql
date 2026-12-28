-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 01_gerar_parquet.sql  (DuckDB)
--
-- Converte cada CSV do recorte (dados\csv) num arquivo Parquet (dados\parquet),
-- um por tabela. São os mesmos CSVs que carregam o PostgreSQL, e cada coluna
-- recebe o tipo equivalente ao do bancos\postgresql\01_criar_tabelas.sql:
--     smallint -> SMALLINT     integer -> INTEGER     numeric(20,2) -> DECIMAL(20,2)
--     varchar(n) e text -> VARCHAR     date -> DATE     boolean -> BOOLEAN
-- O scripts\3_criar_banco_duckdb.py confere essa equivalência, e a ordem das
-- colunas contra o cabeçalho de cada CSV, antes de converter.
--
-- Leitura dos CSVs: cabeçalho na 1ª linha, vírgula, aspas ("), campo vazio =
-- nulo, sem detecção automática de tipos (os tipos vêm da lista de colunas).
-- O 3_criar_banco_duckdb.py roda cada COPY num processo separado do DuckDB,
-- depois dos comandos SET abaixo, com a pasta dos CSVs em file_search_path e
-- com a pasta do TCC como pasta atual (os Parquet vão para dados/parquet,
-- relativo a ela). Para rodar à mão, na pasta do TCC:
--     ferramentas\duckdb.exe
--     SET file_search_path = 'dados/csv';
--     .read bancos/duckdb/01_gerar_parquet.sql
--
-- Parquet: compressão Snappy e grupos de 122.880 linhas (row groups), os dois
-- padrões do DuckDB. As linhas ficam na ordem do CSV, que é também a ordem em
-- que o PostgreSQL gravou as linhas.
-- ============================================================================

-- Configuração do DuckDB (o 3_criar_banco_duckdb.py aplica estes SET em todo
-- comando): a mesma das consultas e a mesma memória e o mesmo paralelismo do
-- PostgreSQL (bancos\postgresql\00_configurar_servidor.sql). '2GiB' são
-- 2.048 MB, a mesma unidade do '2GB' do PostgreSQL; no DuckDB, '2GB' seriam
-- 2.000.000.000 bytes.
SET memory_limit = '2GiB';             -- teto de memória; o padrão seria 80% da RAM (9,3 GB)
SET threads = 8;                       -- o padrão do DuckDB: uma por thread do processador (8 no i5-1135G7)
SET preserve_insertion_order = true;   -- padrão do DuckDB: o Parquet sai na ordem do CSV

-- ----------------------------------------------------------------------------
-- Tabelas de códigos
-- ----------------------------------------------------------------------------
COPY (SELECT * FROM read_csv('natureza_juridica.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'SMALLINT', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/natureza_juridica.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('qualificacao_socio.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'SMALLINT', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/qualificacao_socio.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('pais.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'SMALLINT', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/pais.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('municipio.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'SMALLINT', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/municipio.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('atividade_economica.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'INTEGER', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/atividade_economica.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('motivo_situacao_cadastral.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'codigo': 'SMALLINT', 'descricao': 'VARCHAR'}))
TO 'dados/parquet/motivo_situacao_cadastral.parquet' (FORMAT parquet, COMPRESSION snappy);

-- ----------------------------------------------------------------------------
-- Estabelecimento Empresarial (estabelecimento + empresa + SIMPLES), 41 colunas
-- ----------------------------------------------------------------------------
COPY (SELECT * FROM read_csv('estabelecimento_empresarial.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {
            'cnpj_basico': 'VARCHAR',
            'cnpj_ordem': 'VARCHAR',
            'cnpj_dv': 'VARCHAR',
            'identificador_matriz_filial': 'SMALLINT',
            'razao_social': 'VARCHAR',
            'nome_fantasia': 'VARCHAR',
            'natureza_juridica': 'SMALLINT',
            'qualificacao_responsavel': 'SMALLINT',
            'capital_social': 'DECIMAL(20,2)',
            'porte_empresa': 'SMALLINT',
            'ente_federativo_responsavel': 'VARCHAR',
            'situacao_cadastral': 'SMALLINT',
            'data_situacao_cadastral': 'DATE',
            'motivo_situacao_cadastral': 'SMALLINT',
            'data_inicio_atividade': 'DATE',
            'cnae_fiscal_principal': 'INTEGER',
            'situacao_especial': 'VARCHAR',
            'data_situacao_especial': 'DATE',
            'nome_cidade_exterior': 'VARCHAR',
            'pais': 'SMALLINT',
            'tipo_logradouro': 'VARCHAR',
            'logradouro': 'VARCHAR',
            'numero': 'VARCHAR',
            'complemento': 'VARCHAR',
            'bairro': 'VARCHAR',
            'cep': 'VARCHAR',
            'uf': 'VARCHAR',
            'municipio': 'SMALLINT',
            'ddd_1': 'VARCHAR',
            'telefone_1': 'VARCHAR',
            'ddd_2': 'VARCHAR',
            'telefone_2': 'VARCHAR',
            'ddd_fax': 'VARCHAR',
            'fax': 'VARCHAR',
            'correio_eletronico': 'VARCHAR',
            'opcao_simples': 'BOOLEAN',
            'data_opcao_simples': 'DATE',
            'data_exclusao_simples': 'DATE',
            'opcao_mei': 'BOOLEAN',
            'data_opcao_mei': 'DATE',
            'data_exclusao_mei': 'DATE'
        }))
TO 'dados/parquet/estabelecimento_empresarial.parquet' (FORMAT parquet, COMPRESSION snappy);

-- ----------------------------------------------------------------------------
-- Observação B: cada CNAE secundária de cada estabelecimento, uma por linha
-- ----------------------------------------------------------------------------
COPY (SELECT * FROM read_csv('estabelecimento_cnae_secundaria.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'cnpj_basico': 'VARCHAR', 'cnpj_ordem': 'VARCHAR', 'codigo_cnae': 'INTEGER'}))
TO 'dados/parquet/estabelecimento_cnae_secundaria.parquet' (FORMAT parquet, COMPRESSION snappy);

-- ----------------------------------------------------------------------------
-- Sócio e o relacionamento N:N faz parte
-- ----------------------------------------------------------------------------
COPY (SELECT * FROM read_csv('socio.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {
            'id': 'INTEGER',
            'identificador_socio': 'SMALLINT',
            'nome_socio': 'VARCHAR',
            'cnpj_cpf_socio': 'VARCHAR',
            'qualificacao_socio': 'SMALLINT',
            'data_entrada_sociedade': 'DATE',
            'pais': 'SMALLINT',
            'representante_legal': 'VARCHAR',
            'nome_representante': 'VARCHAR',
            'qualificacao_representante_legal': 'SMALLINT',
            'faixa_etaria': 'SMALLINT'
        }))
TO 'dados/parquet/socio.parquet' (FORMAT parquet, COMPRESSION snappy);

COPY (SELECT * FROM read_csv('faz_parte.csv',
        header = true, auto_detect = false, delim = ',', quote = '"', escape = '"',
        nullstr = '', allow_quoted_nulls = false,
        columns = {'socio_id': 'INTEGER', 'cnpj_basico': 'VARCHAR', 'cnpj_ordem': 'VARCHAR'}))
TO 'dados/parquet/faz_parte.parquet' (FORMAT parquet, COMPRESSION snappy);
