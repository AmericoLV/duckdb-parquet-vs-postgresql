-- C06 Motivos das baixas
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral (filtro), motivo_situacao_cadastral (agrupamento); motivo_situacao_cadastral: codigo e descricao (agrupamento)
SELECT mo.codigo, mo.descricao AS motivo, COUNT(*) AS baixados
FROM estabelecimento_empresarial e
JOIN motivo_situacao_cadastral mo
  ON mo.codigo = e.motivo_situacao_cadastral
WHERE e.situacao_cadastral = 8
GROUP BY mo.codigo, mo.descricao
ORDER BY baixados DESC, mo.codigo
LIMIT 10;
