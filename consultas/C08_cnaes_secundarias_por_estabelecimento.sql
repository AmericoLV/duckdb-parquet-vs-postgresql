-- C08 Quantidade de CNAEs secundárias por estabelecimento ativo
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_cnae_secundaria: cnpj_basico e cnpj_ordem (agrupamento, chave primária); estabelecimento_empresarial: situacao_cadastral (filtro)
SELECT COALESCE(s.quantidade, 0) AS cnaes_secundarias,
       COUNT(*)                  AS estabelecimentos
FROM estabelecimento_empresarial e
LEFT JOIN (SELECT cnpj_basico, cnpj_ordem, COUNT(*) AS quantidade
           FROM estabelecimento_cnae_secundaria
           GROUP BY cnpj_basico, cnpj_ordem) s
       ON s.cnpj_basico = e.cnpj_basico AND s.cnpj_ordem = e.cnpj_ordem
WHERE e.situacao_cadastral = 2
GROUP BY COALESCE(s.quantidade, 0)
ORDER BY cnaes_secundarias;
