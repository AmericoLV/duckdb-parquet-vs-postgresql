-- C12 Busca por parte do nome fantasia
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: nome_fantasia (filtro, índice de trigramas) e situacao_cadastral (filtro)
SELECT cnpj_basico, cnpj_ordem, nome_fantasia, uf
FROM estabelecimento_empresarial
WHERE nome_fantasia LIKE '%MODA PRAIA%' AND situacao_cadastral = 2
ORDER BY cnpj_basico, cnpj_ordem
LIMIT 20;
