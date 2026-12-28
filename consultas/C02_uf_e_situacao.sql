-- C02 Estabelecimentos por UF e situação cadastral
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: uf e situacao_cadastral (agrupamento)
SELECT uf, situacao_cadastral, COUNT(*) AS estabelecimentos
FROM estabelecimento_empresarial
GROUP BY uf, situacao_cadastral
ORDER BY uf, situacao_cadastral;
