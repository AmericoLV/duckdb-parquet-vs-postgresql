-- C17 Sócios por país de origem e qualificação
-- Grupo: Sócios
-- Filtro e agregação: socio: pais e qualificacao_socio (agrupamento); pais e qualificacao_socio: descricao (agrupamento)
SELECT s.pais, p.descricao AS pais_de_origem,
       s.qualificacao_socio, q.descricao AS qualificacao,
       COUNT(*) AS socios
FROM socio s
LEFT JOIN pais p ON p.codigo = s.pais
JOIN qualificacao_socio q ON q.codigo = s.qualificacao_socio
GROUP BY s.pais, p.descricao, s.qualificacao_socio, q.descricao
ORDER BY s.pais, s.qualificacao_socio;
