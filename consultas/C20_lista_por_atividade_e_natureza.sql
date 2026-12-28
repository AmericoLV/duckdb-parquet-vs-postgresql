-- C20 Estabelecimentos por atividade econômica e natureza jurídica
-- Grupo: Listas de estabelecimentos
-- Filtro e agregação: estabelecimento_cnae_secundaria: codigo_cnae (filtro); estabelecimento_empresarial: natureza_juridica (filtro)
SELECT e.cnpj_basico, e.cnpj_ordem, e.cnpj_dv, e.razao_social, e.nome_fantasia,
       e.situacao_cadastral, e.uf, e.municipio
FROM estabelecimento_empresarial e
JOIN estabelecimento_cnae_secundaria c
  ON c.cnpj_basico = e.cnpj_basico AND c.cnpj_ordem = e.cnpj_ordem
WHERE c.codigo_cnae = 1411801
  AND e.natureza_juridica = 2062;
