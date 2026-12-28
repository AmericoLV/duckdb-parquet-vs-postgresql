-- C05 Os 20 municípios com mais estabelecimentos ativos
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral (filtro), municipio e uf (agrupamento); municipio: codigo e descricao (agrupamento)
SELECT m.codigo, m.descricao AS municipio, e.uf, COUNT(*) AS ativos
FROM estabelecimento_empresarial e
JOIN municipio m ON m.codigo = e.municipio
WHERE e.situacao_cadastral = 2
GROUP BY m.codigo, m.descricao, e.uf
ORDER BY ativos DESC, m.codigo
LIMIT 20;
