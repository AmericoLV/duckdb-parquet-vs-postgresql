-- C04 Simples Nacional e MEI entre os ativos, por UF
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral (filtro), uf (agrupamento), opcao_simples e opcao_mei (filtros das contagens)
SELECT uf,
       COUNT(*)                              AS ativos,
       COUNT(*) FILTER (WHERE opcao_simples) AS optantes_simples,
       COUNT(*) FILTER (WHERE opcao_mei)     AS optantes_mei,
       ROUND(100.0 * COUNT(*) FILTER (WHERE opcao_mei) / COUNT(*), 1)
                                             AS percentual_mei
FROM estabelecimento_empresarial
WHERE situacao_cadastral = 2
GROUP BY uf
ORDER BY uf;
