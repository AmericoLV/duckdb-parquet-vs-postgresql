-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 03_criar_indices.sql  (PostgreSQL)
--
-- Índices para as 25 consultas do benchmark (pasta consultas\). Roda depois
-- do 02_criar_chaves.sql, pelo scripts\5_preparar_consultas_postgresql.py, que
-- mede o tempo de cada CREATE INDEX e o tamanho de cada índice.
--
-- Regra: toda coluna usada nas consultas como filtro (WHERE, FILTER, EXISTS e
-- NOT EXISTS) ou como parâmetro de agregação (GROUP BY, PARTITION BY e
-- argumento de COUNT DISTINCT, AVG e PERCENTILE_CONT) tem um índice. As colunas
-- que já são a primeira coluna de uma chave primária já têm o índice da chave
-- (cnpj_basico de estabelecimento_empresarial e de estabelecimento_cnae_secundaria,
-- socio.id, faz_parte.socio_id e o codigo das tabelas de códigos).
--
-- Os índices são de árvore B, um por coluna, com duas exceções:
--   - nome_fantasia, usado com LIKE '%...%' (C12): a árvore B não atende a uma
--     busca por parte do texto, então o índice é GIN de trigramas (pg_trgm);
--   - faz_parte (cnpj_basico, cnpj_ordem): as duas colunas formam a chave
--     estrangeira para o estabelecimento e são sempre usadas juntas (C09, C18,
--     C23, C24 e C25).
--
-- O DuckDB não tem índices: as views leem os arquivos Parquet, que só guardam
-- o menor e o maior valor de cada coluna em cada grupo de linhas.
-- ============================================================================

-- Apaga os índices de uma execução anterior, para que cada CREATE INDEX seja medido do zero
DROP INDEX IF EXISTS
    ix_estab_situacao_cadastral, ix_estab_opcao_mei, ix_estab_opcao_simples, ix_estab_uf,
    ix_estab_data_inicio_atividade, ix_estab_municipio, ix_estab_motivo_situacao_cadastral,
    ix_estab_identificador_matriz_filial, ix_estab_porte_empresa, ix_estab_capital_social,
    ix_estab_natureza_juridica, ix_estab_nome_fantasia_trgm, ix_cnae_secundaria_codigo_cnae,
    ix_socio_pais, ix_socio_qualificacao_socio, ix_socio_faixa_etaria, ix_socio_nome_socio,
    ix_socio_cnpj_cpf_socio, ix_faz_parte_estabelecimento, ix_municipio_descricao,
    ix_motivo_situacao_cadastral_descricao, ix_atividade_economica_descricao, ix_pais_descricao,
    ix_qualificacao_socio_descricao;

-- Trigramas, para o LIKE '%...%' (extensão que vem com o PostgreSQL)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- ----------------------------------------------------------------------------
-- estabelecimento_empresarial
-- ----------------------------------------------------------------------------
CREATE INDEX ix_estab_situacao_cadastral ON estabelecimento_empresarial (situacao_cadastral);                 -- C01, C04 a C06, C08 a C12
CREATE INDEX ix_estab_opcao_mei ON estabelecimento_empresarial (opcao_mei);                                   -- C01, C04
CREATE INDEX ix_estab_opcao_simples ON estabelecimento_empresarial (opcao_simples);                           -- C04
CREATE INDEX ix_estab_uf ON estabelecimento_empresarial (uf);                                                 -- C02, C04, C05, C10
CREATE INDEX ix_estab_data_inicio_atividade ON estabelecimento_empresarial (data_inicio_atividade);           -- C03
CREATE INDEX ix_estab_municipio ON estabelecimento_empresarial (municipio);                                   -- C05, C10, C21, C22
CREATE INDEX ix_estab_motivo_situacao_cadastral ON estabelecimento_empresarial (motivo_situacao_cadastral);   -- C06
CREATE INDEX ix_estab_identificador_matriz_filial ON estabelecimento_empresarial (identificador_matriz_filial); -- C11
CREATE INDEX ix_estab_porte_empresa ON estabelecimento_empresarial (porte_empresa);                           -- C11
CREATE INDEX ix_estab_capital_social ON estabelecimento_empresarial (capital_social);                         -- C11
CREATE INDEX ix_estab_natureza_juridica ON estabelecimento_empresarial (natureza_juridica);                   -- C20, C22
CREATE INDEX ix_estab_nome_fantasia_trgm ON estabelecimento_empresarial USING gin (nome_fantasia gin_trgm_ops); -- C12

-- ----------------------------------------------------------------------------
-- estabelecimento_cnae_secundaria
-- ----------------------------------------------------------------------------
CREATE INDEX ix_cnae_secundaria_codigo_cnae ON estabelecimento_cnae_secundaria (codigo_cnae);                -- C07, C19 a C21

-- ----------------------------------------------------------------------------
-- socio e faz_parte
-- ----------------------------------------------------------------------------
CREATE INDEX ix_socio_pais ON socio (pais);                                                                   -- C15, C17, C23
CREATE INDEX ix_socio_qualificacao_socio ON socio (qualificacao_socio);                                       -- C16, C17
CREATE INDEX ix_socio_faixa_etaria ON socio (faixa_etaria);                                                   -- C09
CREATE INDEX ix_socio_nome_socio ON socio (nome_socio);                                                       -- C18, C25
CREATE INDEX ix_socio_cnpj_cpf_socio ON socio (cnpj_cpf_socio);                                               -- C18
CREATE INDEX ix_faz_parte_estabelecimento ON faz_parte (cnpj_basico, cnpj_ordem);                             -- C09, C18, C23 a C25

-- ----------------------------------------------------------------------------
-- Tabelas de códigos: a descrição, que entra no GROUP BY ao lado do código
-- ----------------------------------------------------------------------------
CREATE INDEX ix_municipio_descricao ON municipio (descricao);                                                 -- C05, C10
CREATE INDEX ix_motivo_situacao_cadastral_descricao ON motivo_situacao_cadastral (descricao);                 -- C06
CREATE INDEX ix_atividade_economica_descricao ON atividade_economica (descricao);                             -- C07
CREATE INDEX ix_pais_descricao ON pais (descricao);                                                           -- C15, C17
CREATE INDEX ix_qualificacao_socio_descricao ON qualificacao_socio (descricao);                               -- C16, C17
