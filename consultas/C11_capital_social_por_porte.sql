-- C11 Capital social das matrizes ativas, por porte
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: identificador_matriz_filial e situacao_cadastral (filtros), porte_empresa (agrupamento), capital_social (mediana e média)
SELECT porte_empresa,
       COUNT(*) AS matrizes,
       ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY capital_social)
                  AS NUMERIC), 2) AS mediana,
       ROUND(AVG(capital_social), 2) AS media
FROM estabelecimento_empresarial
WHERE identificador_matriz_filial = 1 AND situacao_cadastral = 2
GROUP BY porte_empresa
ORDER BY porte_empresa NULLS LAST;
