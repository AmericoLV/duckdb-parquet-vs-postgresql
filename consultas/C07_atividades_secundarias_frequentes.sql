-- C07 As 15 atividades secundárias mais frequentes
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_cnae_secundaria: codigo_cnae (agrupamento); atividade_economica: codigo e descricao (agrupamento)
SELECT a.codigo, a.descricao AS atividade, COUNT(*) AS estabelecimentos
FROM estabelecimento_cnae_secundaria c
JOIN atividade_economica a ON a.codigo = c.codigo_cnae
GROUP BY a.codigo, a.descricao
ORDER BY estabelecimentos DESC, a.codigo
LIMIT 15;
