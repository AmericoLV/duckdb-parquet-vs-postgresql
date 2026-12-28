-- C16 Sócios por qualificação
-- Grupo: Sócios
-- Filtro e agregação: socio: qualificacao_socio (agrupamento); qualificacao_socio: descricao (agrupamento)
SELECT s.qualificacao_socio, q.descricao AS qualificacao, COUNT(*) AS socios
FROM socio s
JOIN qualificacao_socio q ON q.codigo = s.qualificacao_socio
GROUP BY s.qualificacao_socio, q.descricao
ORDER BY socios DESC, s.qualificacao_socio;
