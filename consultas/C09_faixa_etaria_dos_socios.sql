-- C09 Faixa etária dos sócios de estabelecimentos ativos
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: situacao_cadastral (filtro); socio: faixa_etaria (agrupamento) e id (contagem distinta, chave primária)
SELECT s.faixa_etaria, COUNT(DISTINCT s.id) AS socios
FROM socio s
JOIN faz_parte f ON f.socio_id = s.id
JOIN estabelecimento_empresarial e
  ON e.cnpj_basico = f.cnpj_basico AND e.cnpj_ordem = f.cnpj_ordem
WHERE e.situacao_cadastral = 2
GROUP BY s.faixa_etaria
ORDER BY s.faixa_etaria;
