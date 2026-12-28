-- C03 Aberturas de estabelecimentos por ano
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: data_inicio_atividade (filtro e agrupamento pelo ano)
SELECT EXTRACT(YEAR FROM data_inicio_atividade) AS ano,
       COUNT(*)                                 AS aberturas
FROM estabelecimento_empresarial
WHERE data_inicio_atividade >= DATE '2000-01-01'
GROUP BY ano
ORDER BY ano;
