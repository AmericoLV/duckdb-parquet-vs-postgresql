-- C15 Sócios por país de origem
-- Grupo: Sócios
-- Filtro e agregação: socio: pais (agrupamento); pais: descricao (agrupamento)
SELECT s.pais, p.descricao AS pais_de_origem, COUNT(*) AS socios
FROM socio s
LEFT JOIN pais p ON p.codigo = s.pais
GROUP BY s.pais, p.descricao
ORDER BY socios DESC, s.pais;
