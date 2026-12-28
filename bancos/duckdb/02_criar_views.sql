-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 02_criar_views.sql  (DuckDB)
--
-- Cria no banco bancos\duckdb\tcc_cnpj.duckdb uma view para cada tabela, com
-- o mesmo nome da tabela no PostgreSQL. Cada view lê o seu arquivo Parquet, em
-- dados\parquet: os dados ficam só nos arquivos .parquet, e o tcc_cnpj.duckdb
-- guarda apenas as definições. Assim um mesmo SQL roda com o mesmo texto nos
-- dois bancos.
--
-- O Parquet não tem chave primária, chave estrangeira nem regra CHECK. Os
-- dados são os mesmos que o PostgreSQL validou com essas regras.
-- ============================================================================

CREATE OR REPLACE VIEW natureza_juridica AS
    SELECT * FROM read_parquet('dados/parquet/natureza_juridica.parquet');
CREATE OR REPLACE VIEW qualificacao_socio AS
    SELECT * FROM read_parquet('dados/parquet/qualificacao_socio.parquet');
CREATE OR REPLACE VIEW pais AS
    SELECT * FROM read_parquet('dados/parquet/pais.parquet');
CREATE OR REPLACE VIEW municipio AS
    SELECT * FROM read_parquet('dados/parquet/municipio.parquet');
CREATE OR REPLACE VIEW atividade_economica AS
    SELECT * FROM read_parquet('dados/parquet/atividade_economica.parquet');
CREATE OR REPLACE VIEW motivo_situacao_cadastral AS
    SELECT * FROM read_parquet('dados/parquet/motivo_situacao_cadastral.parquet');
CREATE OR REPLACE VIEW estabelecimento_empresarial AS
    SELECT * FROM read_parquet('dados/parquet/estabelecimento_empresarial.parquet');
CREATE OR REPLACE VIEW estabelecimento_cnae_secundaria AS
    SELECT * FROM read_parquet('dados/parquet/estabelecimento_cnae_secundaria.parquet');
CREATE OR REPLACE VIEW socio AS
    SELECT * FROM read_parquet('dados/parquet/socio.parquet');
CREATE OR REPLACE VIEW faz_parte AS
    SELECT * FROM read_parquet('dados/parquet/faz_parte.parquet');

COMMENT ON VIEW natureza_juridica IS 'Entidade Natureza Jurídica (tabela de códigos da Receita).';
COMMENT ON VIEW qualificacao_socio IS 'Entidade Qualificação Sócios (tabela de códigos da Receita).';
COMMENT ON VIEW pais IS 'Entidade País (tabela de códigos da Receita).';
COMMENT ON VIEW municipio IS 'Entidade Município (tabela de códigos da Receita; código do SIAFI, não do IBGE).';
COMMENT ON VIEW atividade_economica IS 'Entidade Atividade Econômica (CNAES): subclasses da CNAE. Código 4781400 = 4781-4/00.';
COMMENT ON VIEW motivo_situacao_cadastral IS 'Entidade Motivo Situação Cadastral (tabela de códigos da Receita).';
COMMENT ON VIEW estabelecimento_empresarial IS 'Entidade Estabelecimento Empresarial: estabelecimento com os dados da empresa e do SIMPLES (Obs. C).';
COMMENT ON VIEW estabelecimento_cnae_secundaria IS 'Observação B: cada CNAE secundária de cada estabelecimento do recorte, uma por linha.';
COMMENT ON VIEW socio IS 'Entidade Sócio: um registro do quadro de sócios de uma empresa.';
COMMENT ON VIEW faz_parte IS 'Relacionamento N:N "faz parte" entre Sócio e Estabelecimento Empresarial.';
