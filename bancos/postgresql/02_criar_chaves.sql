-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 02_criar_chaves.sql  (PostgreSQL)
--
-- Roda UMA vez, depois da carga dos CSVs. Cria as 10 chaves primárias e as 11
-- chaves estrangeiras: uma por relacionamento do diagrama (o "faz parte", que
-- é N:N, tem duas) e as duas da Observação B (CNAE secundária), que ligam cada
-- linha de estabelecimento_cnae_secundaria ao estabelecimento e à atividade.
-- Cada chave estrangeira de relacionamento tem o nome dele, para o diagrama do
-- pgAdmin (ERD) bater com o conceitual.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Chaves primárias
-- ----------------------------------------------------------------------------
ALTER TABLE natureza_juridica         ADD CONSTRAINT pk_natureza_juridica         PRIMARY KEY (codigo);
ALTER TABLE qualificacao_socio        ADD CONSTRAINT pk_qualificacao_socio        PRIMARY KEY (codigo);
ALTER TABLE pais                      ADD CONSTRAINT pk_pais                      PRIMARY KEY (codigo);
ALTER TABLE municipio                 ADD CONSTRAINT pk_municipio                 PRIMARY KEY (codigo);
ALTER TABLE atividade_economica       ADD CONSTRAINT pk_atividade_economica       PRIMARY KEY (codigo);
ALTER TABLE motivo_situacao_cadastral ADD CONSTRAINT pk_motivo_situacao_cadastral PRIMARY KEY (codigo);

ALTER TABLE estabelecimento_empresarial
    ADD CONSTRAINT pk_estabelecimento_empresarial PRIMARY KEY (cnpj_basico, cnpj_ordem);
ALTER TABLE estabelecimento_cnae_secundaria
    ADD CONSTRAINT pk_estabelecimento_cnae_secundaria PRIMARY KEY (cnpj_basico, cnpj_ordem, codigo_cnae);
ALTER TABLE socio
    ADD CONSTRAINT pk_socio PRIMARY KEY (id);
ALTER TABLE faz_parte
    ADD CONSTRAINT pk_faz_parte PRIMARY KEY (socio_id, cnpj_basico, cnpj_ordem);

-- ----------------------------------------------------------------------------
-- Chaves estrangeiras (relacionamentos do diagrama)
-- ----------------------------------------------------------------------------
-- classifica: Estabelecimento Empresarial (0,n) -- (1,1) Natureza Jurídica
ALTER TABLE estabelecimento_empresarial ADD CONSTRAINT fk_classifica
    FOREIGN KEY (natureza_juridica) REFERENCES natureza_juridica (codigo);

-- exerce: Estabelecimento Empresarial (0,n) -- (1,1) Atividade Econômica (CNAE principal)
ALTER TABLE estabelecimento_empresarial ADD CONSTRAINT fk_exerce
    FOREIGN KEY (cnae_fiscal_principal) REFERENCES atividade_economica (codigo);

-- possui um: Estabelecimento Empresarial (0,n) -- (1,1) Motivo Situação Cadastral
ALTER TABLE estabelecimento_empresarial ADD CONSTRAINT fk_possui_um
    FOREIGN KEY (motivo_situacao_cadastral) REFERENCES motivo_situacao_cadastral (codigo);

-- está localizado: Estabelecimento Empresarial (0,n) -- (0,1) País (o país pode ficar nulo)
ALTER TABLE estabelecimento_empresarial ADD CONSTRAINT fk_esta_localizado_pais
    FOREIGN KEY (pais) REFERENCES pais (codigo);

-- está localizado: Estabelecimento Empresarial (0,n) -- (1,1) Município
ALTER TABLE estabelecimento_empresarial ADD CONSTRAINT fk_esta_localizado_municipio
    FOREIGN KEY (municipio) REFERENCES municipio (codigo);

-- Observação B (CNAE secundária): cada linha aponta para o estabelecimento e para a atividade
ALTER TABLE estabelecimento_cnae_secundaria ADD CONSTRAINT fk_cnae_secundaria_estabelecimento
    FOREIGN KEY (cnpj_basico, cnpj_ordem) REFERENCES estabelecimento_empresarial (cnpj_basico, cnpj_ordem);
ALTER TABLE estabelecimento_cnae_secundaria ADD CONSTRAINT fk_cnae_secundaria_atividade
    FOREIGN KEY (codigo_cnae) REFERENCES atividade_economica (codigo);

-- faz parte (N:N): Sócio (0,n) -- (1,n) Estabelecimento Empresarial (o estabelecimento pode não ter sócio)
ALTER TABLE faz_parte ADD CONSTRAINT fk_faz_parte_socio
    FOREIGN KEY (socio_id) REFERENCES socio (id);
ALTER TABLE faz_parte ADD CONSTRAINT fk_faz_parte_estabelecimento
    FOREIGN KEY (cnpj_basico, cnpj_ordem) REFERENCES estabelecimento_empresarial (cnpj_basico, cnpj_ordem);

-- é qualificado: Sócio (0,n) -- (1,1) Qualificação Sócios
ALTER TABLE socio ADD CONSTRAINT fk_e_qualificado
    FOREIGN KEY (qualificacao_socio) REFERENCES qualificacao_socio (codigo);

-- tem origem em: Sócio (0,n) -- (1,1) País
ALTER TABLE socio ADD CONSTRAINT fk_tem_origem_em
    FOREIGN KEY (pais) REFERENCES pais (codigo);

COMMENT ON CONSTRAINT fk_classifica ON estabelecimento_empresarial IS 'Relacionamento "classifica" (Natureza Jurídica).';
COMMENT ON CONSTRAINT fk_exerce ON estabelecimento_empresarial IS 'Relacionamento "exerce" (Atividade Econômica, CNAE principal).';
COMMENT ON CONSTRAINT fk_possui_um ON estabelecimento_empresarial IS 'Relacionamento "possui um" (Motivo Situação Cadastral).';
COMMENT ON CONSTRAINT fk_esta_localizado_pais ON estabelecimento_empresarial IS 'Relacionamento "está localizado" (País).';
COMMENT ON CONSTRAINT fk_esta_localizado_municipio ON estabelecimento_empresarial IS 'Relacionamento "está localizado" (Município).';
COMMENT ON CONSTRAINT fk_cnae_secundaria_estabelecimento ON estabelecimento_cnae_secundaria IS 'Observação B: estabelecimento que tem a CNAE secundária.';
COMMENT ON CONSTRAINT fk_cnae_secundaria_atividade ON estabelecimento_cnae_secundaria IS 'Observação B: atividade econômica da CNAE secundária.';
COMMENT ON CONSTRAINT fk_faz_parte_socio ON faz_parte IS 'Relacionamento N:N "faz parte": lado Sócio.';
COMMENT ON CONSTRAINT fk_faz_parte_estabelecimento ON faz_parte IS 'Relacionamento N:N "faz parte": lado Estabelecimento Empresarial.';
COMMENT ON CONSTRAINT fk_e_qualificado ON socio IS 'Relacionamento "é qualificado" (Qualificação Sócios).';
COMMENT ON CONSTRAINT fk_tem_origem_em ON socio IS 'Relacionamento "tem origem em" (País).';
