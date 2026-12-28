-- C01 Indicadores gerais do painel
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral e opcao_mei (filtros das contagens), cnpj_basico (contagem distinta)
SELECT COUNT(*)                                       AS estabelecimentos,
       COUNT(*) FILTER (WHERE situacao_cadastral = 2) AS ativos,
       COUNT(*) FILTER (WHERE opcao_mei)              AS optantes_mei,
       COUNT(DISTINCT cnpj_basico)                    AS empresas
FROM estabelecimento_empresarial;
