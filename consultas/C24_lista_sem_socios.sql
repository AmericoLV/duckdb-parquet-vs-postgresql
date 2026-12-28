-- C24 Estabelecimentos sem sócios
-- Grupo: Listas de estabelecimentos
-- Filtro e agregação: faz_parte: cnpj_basico e cnpj_ordem (antijunção)
SELECT e.cnpj_basico, e.cnpj_ordem, e.cnpj_dv, e.razao_social, e.nome_fantasia,
       e.situacao_cadastral, e.uf, e.municipio
FROM estabelecimento_empresarial e
WHERE NOT EXISTS (SELECT 1
                  FROM faz_parte f
                  WHERE f.cnpj_basico = e.cnpj_basico
                    AND f.cnpj_ordem = e.cnpj_ordem);
