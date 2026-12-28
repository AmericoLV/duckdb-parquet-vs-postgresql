-- C10 Os 3 municípios com mais ativos em cada UF
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral (filtro), uf e municipio (agrupamento e partição); municipio: codigo e descricao (agrupamento)
SELECT uf, codigo, municipio, ativos, posicao
FROM (SELECT e.uf, m.codigo, m.descricao AS municipio, COUNT(*) AS ativos,
             ROW_NUMBER() OVER (PARTITION BY e.uf
                                ORDER BY COUNT(*) DESC, m.codigo) AS posicao
      FROM estabelecimento_empresarial e
      JOIN municipio m ON m.codigo = e.municipio
      WHERE e.situacao_cadastral = 2
      GROUP BY e.uf, m.codigo, m.descricao) t
WHERE posicao <= 3
ORDER BY uf, posicao;
