-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 01_criar_tabelas.sql  (PostgreSQL)
--
-- Cria as 10 tabelas, ainda sem chaves. As chaves primárias e estrangeiras
-- ficam no 02_criar_chaves.sql, que roda DEPOIS da carga dos dados: carregar
-- com as chaves já criadas deixaria a carga bem mais lenta. No fim, define o
-- número de processos auxiliares das quatro tabelas grandes.
--
-- Os comentários das colunas seguem o dicionário de dados da Receita
-- (documentacao\cnpj-dicionario de dados.pdf).
--
-- Do diagrama para as tabelas
--   Entidades
--     Estabelecimento Empresarial ... estabelecimento_empresarial
--                                     (estabelecimento + empresa + SIMPLES)
--     Sócio ......................... socio
--     Natureza Jurídica ............. natureza_juridica
--     Qualificação Sócios ........... qualificacao_socio
--     País .......................... pais
--     Município ..................... municipio
--     Atividade Econômica (CNAES) ... atividade_economica
--     Motivo Situação Cadastral ..... motivo_situacao_cadastral
--   Relacionamentos
--     classifica, exerce, possui um, está localizado (2x), é qualificado e
--     tem origem em viram chaves estrangeiras (02_criar_chaves.sql).
--     faz parte (N:N) vira a tabela faz_parte.
--   Observações
--     A: socio.faixa_etaria
--     B: tabela estabelecimento_cnae_secundaria (uma linha para cada CNAE
--        secundária de cada estabelecimento)
--     C: colunas opcao_simples ... data_exclusao_mei de estabelecimento_empresarial
-- ============================================================================

DROP TABLE IF EXISTS
    faz_parte, socio, estabelecimento_cnae_secundaria, estabelecimento_empresarial,
    natureza_juridica, qualificacao_socio, pais, municipio, atividade_economica,
    motivo_situacao_cadastral
    CASCADE;

-- ----------------------------------------------------------------------------
-- Tabelas de códigos da Receita (código + descrição)
-- ----------------------------------------------------------------------------
CREATE TABLE natureza_juridica (
    codigo    smallint NOT NULL,
    descricao text     NOT NULL
);

CREATE TABLE qualificacao_socio (
    codigo    smallint NOT NULL,
    descricao text     NOT NULL
);

CREATE TABLE pais (
    codigo    smallint NOT NULL,
    descricao text     NOT NULL
);

CREATE TABLE municipio (
    codigo    smallint NOT NULL,
    descricao text     NOT NULL
);

CREATE TABLE atividade_economica (
    codigo    integer  NOT NULL,
    descricao text     NOT NULL
);

CREATE TABLE motivo_situacao_cadastral (
    codigo    smallint NOT NULL,
    descricao text     NOT NULL
);

COMMENT ON TABLE natureza_juridica IS 'Entidade Natureza Jurídica (tabela de códigos da Receita).';
COMMENT ON TABLE qualificacao_socio IS 'Entidade Qualificação Sócios (tabela de códigos da Receita).';
COMMENT ON TABLE pais IS 'Entidade País (tabela de códigos da Receita).';
COMMENT ON TABLE municipio IS 'Entidade Município (tabela de códigos da Receita; código do SIAFI, não do IBGE).';
COMMENT ON TABLE atividade_economica IS 'Entidade Atividade Econômica (CNAES): subclasses da CNAE. Código 4781400 = 4781-4/00.';
COMMENT ON TABLE motivo_situacao_cadastral IS 'Entidade Motivo Situação Cadastral (tabela de códigos da Receita).';

COMMENT ON COLUMN natureza_juridica.codigo IS 'Código da natureza jurídica (ex.: 2062 = sociedade empresária limitada, 2135 = empresário individual).';
COMMENT ON COLUMN natureza_juridica.descricao IS 'Nome da natureza jurídica.';
COMMENT ON COLUMN qualificacao_socio.codigo IS 'Código da qualificação do sócio (ex.: 49 = sócio-administrador).';
COMMENT ON COLUMN qualificacao_socio.descricao IS 'Nome da qualificação do sócio.';
COMMENT ON COLUMN pais.codigo IS 'Código do país (ex.: 105 = Brasil).';
COMMENT ON COLUMN pais.descricao IS 'Nome do país.';
COMMENT ON COLUMN municipio.codigo IS 'Código do município na Receita (tabela do SIAFI, não é o código do IBGE).';
COMMENT ON COLUMN municipio.descricao IS 'Nome do município.';
COMMENT ON COLUMN atividade_economica.codigo IS 'Código da subclasse CNAE, 7 dígitos sem pontuação (4781400 = 4781-4/00).';
COMMENT ON COLUMN atividade_economica.descricao IS 'Nome da atividade econômica.';
COMMENT ON COLUMN motivo_situacao_cadastral.codigo IS 'Código do motivo da situação cadastral (0 = sem motivo).';
COMMENT ON COLUMN motivo_situacao_cadastral.descricao IS 'Descrição do motivo da situação cadastral.';

-- ----------------------------------------------------------------------------
-- Estabelecimento Empresarial: uma linha por estabelecimento (matriz ou filial)
-- que tem o CNAE do recorte como principal. Os dados da empresa
-- e do SIMPLES (arquivos Empresas e Simples) se repetem em cada estabelecimento
-- da mesma empresa que está no recorte.
-- ----------------------------------------------------------------------------
CREATE TABLE estabelecimento_empresarial (
    -- CNPJ = cnpj_basico (identifica a empresa) + cnpj_ordem + cnpj_dv
    cnpj_basico                 varchar(8)     NOT NULL,
    cnpj_ordem                  varchar(4)     NOT NULL,
    cnpj_dv                     varchar(2)     NOT NULL,
    identificador_matriz_filial smallint       CHECK (identificador_matriz_filial IN (1, 2)),
    razao_social                text,
    nome_fantasia               text,
    natureza_juridica           smallint       NOT NULL,   -- classifica
    qualificacao_responsavel    smallint,
    capital_social              numeric(20, 2),
    porte_empresa               smallint       CHECK (porte_empresa IN (0, 1, 3, 5)),
    ente_federativo_responsavel text,
    situacao_cadastral          smallint       CHECK (situacao_cadastral IN (1, 2, 3, 4, 8)),
    data_situacao_cadastral     date,
    motivo_situacao_cadastral   smallint       NOT NULL,   -- possui um
    data_inicio_atividade       date,
    cnae_fiscal_principal       integer        NOT NULL,   -- exerce
    situacao_especial           text,
    data_situacao_especial      date,
    nome_cidade_exterior        text,
    pais                        smallint,                  -- está localizado (País)
    tipo_logradouro             text,
    logradouro                  text,
    numero                      text,
    complemento                 text,
    bairro                      text,
    cep                         varchar(8),
    uf                          varchar(2),
    municipio                   smallint       NOT NULL,   -- está localizado (Município)
    ddd_1                       text,
    telefone_1                  text,
    ddd_2                       text,
    telefone_2                  text,
    ddd_fax                     text,
    fax                         text,
    correio_eletronico          text,
    opcao_simples               boolean,                   -- Observação C
    data_opcao_simples          date,
    data_exclusao_simples       date,
    opcao_mei                   boolean,
    data_opcao_mei              date,
    data_exclusao_mei           date
);

COMMENT ON TABLE estabelecimento_empresarial IS
    'Entidade Estabelecimento Empresarial: estabelecimento (matriz ou filial) com os dados da empresa e do SIMPLES (Obs. C) na mesma linha. As CNAEs secundárias ficam em estabelecimento_cnae_secundaria (Obs. B). Só estabelecimentos com o CNAE do recorte como principal.';
COMMENT ON COLUMN estabelecimento_empresarial.cnpj_basico IS 'Número base de inscrição no CNPJ: os 8 primeiros caracteres, que identificam a empresa. Texto: tem zeros à esquerda e, desde julho/2026, pode ter letras.';
COMMENT ON COLUMN estabelecimento_empresarial.cnpj_ordem IS 'Número do estabelecimento na inscrição do CNPJ (do 9º ao 12º caractere).';
COMMENT ON COLUMN estabelecimento_empresarial.cnpj_dv IS 'Dígito verificador do CNPJ (os dois últimos dígitos).';
COMMENT ON COLUMN estabelecimento_empresarial.identificador_matriz_filial IS '1 = matriz, 2 = filial.';
COMMENT ON COLUMN estabelecimento_empresarial.razao_social IS 'Dado da empresa (arquivo Empresas): razão social / nome empresarial. Igual em todos os estabelecimentos do mesmo cnpj_basico.';
COMMENT ON COLUMN estabelecimento_empresarial.nome_fantasia IS 'Nome fantasia do estabelecimento.';
COMMENT ON COLUMN estabelecimento_empresarial.natureza_juridica IS 'Dado da empresa. Relacionamento "classifica": código da natureza jurídica.';
COMMENT ON COLUMN estabelecimento_empresarial.qualificacao_responsavel IS 'Dado da empresa: qualificação da pessoa física responsável pela empresa. Código da tabela qualificacao_socio, sem chave estrangeira: o diagrama não tem esse relacionamento.';
COMMENT ON COLUMN estabelecimento_empresarial.capital_social IS 'Dado da empresa: capital social, em reais.';
COMMENT ON COLUMN estabelecimento_empresarial.porte_empresa IS 'Dado da empresa. 0 = não informado, 1 = microempresa, 3 = empresa de pequeno porte, 5 = demais.';
COMMENT ON COLUMN estabelecimento_empresarial.ente_federativo_responsavel IS 'Dado da empresa. Preenchido só para órgãos e entidades públicas (natureza jurídica do grupo 1XXX), ex.: UNIÃO, BAHIA, SÃO PAULO - SP. Vazio nas demais.';
COMMENT ON COLUMN estabelecimento_empresarial.situacao_cadastral IS '1 = nula, 2 = ativa, 3 = suspensa, 4 = inapta, 8 = baixada.';
COMMENT ON COLUMN estabelecimento_empresarial.data_situacao_cadastral IS 'Data do evento da situação cadastral.';
COMMENT ON COLUMN estabelecimento_empresarial.motivo_situacao_cadastral IS 'Relacionamento "possui um": código do motivo da situação cadastral (0 = sem motivo).';
COMMENT ON COLUMN estabelecimento_empresarial.data_inicio_atividade IS 'Data de início da atividade.';
COMMENT ON COLUMN estabelecimento_empresarial.cnae_fiscal_principal IS 'Relacionamento "exerce": código da atividade econômica principal. As secundárias estão na tabela estabelecimento_cnae_secundaria (Obs. B).';
COMMENT ON COLUMN estabelecimento_empresarial.situacao_especial IS 'Situação especial da empresa (texto da Receita).';
COMMENT ON COLUMN estabelecimento_empresarial.data_situacao_especial IS 'Data em que a empresa entrou em situação especial.';
COMMENT ON COLUMN estabelecimento_empresarial.nome_cidade_exterior IS 'Nome da cidade no exterior.';
COMMENT ON COLUMN estabelecimento_empresarial.pais IS 'Relacionamento "está localizado" (País): código do país do endereço (105 = Brasil). A Receita deixa o país vazio na maior parte dos estabelecimentos do Brasil; nesses, o recorte grava 105. Os estabelecimentos no exterior têm UF = EX e município 9707 (EXTERIOR); o que vem sem país fica nulo.';
COMMENT ON COLUMN estabelecimento_empresarial.tipo_logradouro IS 'Descrição do tipo de logradouro (RUA, AVENIDA...).';
COMMENT ON COLUMN estabelecimento_empresarial.logradouro IS 'Nome do logradouro onde fica o estabelecimento.';
COMMENT ON COLUMN estabelecimento_empresarial.numero IS 'Número do endereço. É texto porque, sem número, a Receita grava S/N.';
COMMENT ON COLUMN estabelecimento_empresarial.complemento IS 'Complemento do endereço.';
COMMENT ON COLUMN estabelecimento_empresarial.bairro IS 'Bairro onde fica o estabelecimento.';
COMMENT ON COLUMN estabelecimento_empresarial.cep IS 'CEP do logradouro, 8 dígitos sem traço.';
COMMENT ON COLUMN estabelecimento_empresarial.uf IS 'Sigla da unidade da federação (EX = exterior).';
COMMENT ON COLUMN estabelecimento_empresarial.municipio IS 'Relacionamento "está localizado" (Município): código do município de jurisdição (9707 = EXTERIOR).';
COMMENT ON COLUMN estabelecimento_empresarial.ddd_1 IS 'DDD do telefone 1.';
COMMENT ON COLUMN estabelecimento_empresarial.telefone_1 IS 'Número do telefone 1.';
COMMENT ON COLUMN estabelecimento_empresarial.ddd_2 IS 'DDD do telefone 2.';
COMMENT ON COLUMN estabelecimento_empresarial.telefone_2 IS 'Número do telefone 2.';
COMMENT ON COLUMN estabelecimento_empresarial.ddd_fax IS 'DDD do fax.';
COMMENT ON COLUMN estabelecimento_empresarial.fax IS 'Número do fax.';
COMMENT ON COLUMN estabelecimento_empresarial.correio_eletronico IS 'E-mail do contribuinte.';
COMMENT ON COLUMN estabelecimento_empresarial.opcao_simples IS 'Obs. C. true = S (optante pelo SIMPLES), false = N (não optante), nulo = em branco ("outros", no dicionário) ou empresa sem registro no arquivo Simples.';
COMMENT ON COLUMN estabelecimento_empresarial.data_opcao_simples IS 'Obs. C. Data de opção pelo SIMPLES.';
COMMENT ON COLUMN estabelecimento_empresarial.data_exclusao_simples IS 'Obs. C. Data de exclusão do SIMPLES.';
COMMENT ON COLUMN estabelecimento_empresarial.opcao_mei IS 'Obs. C. true = S (optante pelo MEI), false = N (não optante), nulo = em branco ("outros", no dicionário) ou empresa sem registro no arquivo Simples.';
COMMENT ON COLUMN estabelecimento_empresarial.data_opcao_mei IS 'Obs. C. Data de opção pelo MEI.';
COMMENT ON COLUMN estabelecimento_empresarial.data_exclusao_mei IS 'Obs. C. Data de exclusão do MEI.';

-- ----------------------------------------------------------------------------
-- Observação B (CNAE secundária): uma linha para cada CNAE secundária de cada
-- estabelecimento do recorte. Um estabelecimento pode ter várias, e cada coluna
-- de cada linha guarda um valor só (primeira forma normal).
-- ----------------------------------------------------------------------------
CREATE TABLE estabelecimento_cnae_secundaria (
    cnpj_basico varchar(8) NOT NULL,
    cnpj_ordem  varchar(4) NOT NULL,
    codigo_cnae integer    NOT NULL
);

COMMENT ON TABLE estabelecimento_cnae_secundaria IS 'Observação B: cada CNAE secundária de cada estabelecimento do recorte, uma por linha.';
COMMENT ON COLUMN estabelecimento_cnae_secundaria.cnpj_basico IS 'Estabelecimento empresarial que exerce a atividade secundária (junto com cnpj_ordem).';
COMMENT ON COLUMN estabelecimento_cnae_secundaria.cnpj_ordem IS 'Estabelecimento empresarial que exerce a atividade secundária (junto com cnpj_basico).';
COMMENT ON COLUMN estabelecimento_cnae_secundaria.codigo_cnae IS 'Código da atividade econômica secundária (atividade_economica.codigo), sem os zeros à esquerda. A CNAE repetida no mesmo estabelecimento entra uma vez só.';

-- ----------------------------------------------------------------------------
-- Sócio: um registro do quadro de sócios de uma empresa
-- ----------------------------------------------------------------------------
CREATE TABLE socio (
    id                               integer  NOT NULL,
    identificador_socio              smallint CHECK (identificador_socio IN (1, 2, 3)),
    nome_socio                       text,
    cnpj_cpf_socio                   text,
    qualificacao_socio               smallint NOT NULL,   -- é qualificado
    data_entrada_sociedade           date,
    pais                             smallint,            -- tem origem em
    representante_legal              text,
    nome_representante               text,
    qualificacao_representante_legal smallint,
    faixa_etaria                     smallint CHECK (faixa_etaria BETWEEN 0 AND 9)   -- Observação A
);

COMMENT ON TABLE socio IS 'Entidade Sócio: um registro do quadro de sócios de uma empresa. A ligação com os estabelecimentos é a tabela faz_parte.';
COMMENT ON COLUMN socio.id IS 'Número sequencial dado na geração do recorte (o mesmo no PostgreSQL e no DuckDB).';
COMMENT ON COLUMN socio.identificador_socio IS '1 = pessoa jurídica, 2 = pessoa física, 3 = estrangeiro.';
COMMENT ON COLUMN socio.nome_socio IS 'Nome do sócio pessoa física, ou razão social do sócio pessoa jurídica, ou nome do sócio estrangeiro.';
COMMENT ON COLUMN socio.cnpj_cpf_socio IS 'CNPJ do sócio pessoa jurídica, ou CPF mascarado pela Receita (***123456**). Vazio para sócio estrangeiro.';
COMMENT ON COLUMN socio.qualificacao_socio IS 'Relacionamento "é qualificado": código da qualificação do sócio.';
COMMENT ON COLUMN socio.data_entrada_sociedade IS 'Data de entrada na sociedade.';
COMMENT ON COLUMN socio.pais IS 'Relacionamento "tem origem em": código do país do sócio (105 = Brasil). A Receita só preenche o país do sócio de origem estrangeira, que pode ser pessoa física ou jurídica, não só o de identificador 3. Quando o campo vem vazio no sócio pessoa jurídica ou física, o recorte grava 105; fica nulo só no sócio estrangeiro sem país.';
COMMENT ON COLUMN socio.representante_legal IS 'CPF do representante legal, mascarado pela Receita (***123456**).';
COMMENT ON COLUMN socio.nome_representante IS 'Nome do representante legal.';
COMMENT ON COLUMN socio.qualificacao_representante_legal IS 'Qualificação do representante legal: código da tabela qualificacao_socio, sem chave estrangeira (o diagrama não tem esse relacionamento).';
COMMENT ON COLUMN socio.faixa_etaria IS
    'Observação A, calculada pela Receita a partir da data de nascimento: 1 = 0 a 12 anos, 2 = 13 a 20, 3 = 21 a 30, 4 = 31 a 40, 5 = 41 a 50, 6 = 51 a 60, 7 = 61 a 70, 8 = 71 a 80, 9 = mais de 80, 0 = não se aplica.';

-- ----------------------------------------------------------------------------
-- faz parte (N:N): o sócio entra numa EMPRESA (cnpj_basico), então faz parte
-- de todos os estabelecimentos dela que estão no recorte; e um estabelecimento
-- tem todos os sócios da empresa dele.
-- ----------------------------------------------------------------------------
CREATE TABLE faz_parte (
    socio_id    integer    NOT NULL,
    cnpj_basico varchar(8) NOT NULL,
    cnpj_ordem  varchar(4) NOT NULL
);

COMMENT ON TABLE faz_parte IS 'Relacionamento N:N "faz parte" entre Sócio e Estabelecimento Empresarial.';
COMMENT ON COLUMN faz_parte.socio_id IS 'Sócio (socio.id).';
COMMENT ON COLUMN faz_parte.cnpj_basico IS 'Estabelecimento empresarial do qual o sócio faz parte (junto com cnpj_ordem).';
COMMENT ON COLUMN faz_parte.cnpj_ordem IS 'Estabelecimento empresarial do qual o sócio faz parte (junto com cnpj_basico).';

-- ----------------------------------------------------------------------------
-- Paralelismo nas quatro tabelas grandes: até 7 processos auxiliares
-- ----------------------------------------------------------------------------
-- O PostgreSQL decide quantos processos auxiliares usar numa leitura paralela
-- ou na criação de um índice pelo tamanho da tabela: na maior, de cerca de
-- 1 GB, usaria só 5. Nas quatro tabelas grandes, o número passa a ser 7, para
-- que a criação das chaves primárias (02_criar_chaves.sql), a dos índices das
-- consultas (03_criar_indices.sql) e as consultas paralelas usem as 8 linhas
-- de execução, como as 8 threads do DuckDB (00_configurar_servidor.sql).
ALTER TABLE estabelecimento_empresarial     SET (parallel_workers = 7);
ALTER TABLE estabelecimento_cnae_secundaria SET (parallel_workers = 7);
ALTER TABLE socio                           SET (parallel_workers = 7);
ALTER TABLE faz_parte                       SET (parallel_workers = 7);
