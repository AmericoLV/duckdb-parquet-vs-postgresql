-- C22 Estabelecimentos por natureza jurídica e município
-- Grupo: Listas de estabelecimentos
-- Filtro e agregação: estabelecimento_empresarial: natureza_juridica e municipio (filtros)
SELECT e.cnpj_basico, e.cnpj_ordem, e.cnpj_dv, e.razao_social, e.nome_fantasia,
       e.situacao_cadastral, e.uf, e.municipio
FROM estabelecimento_empresarial e
WHERE e.natureza_juridica = 2062
  AND e.municipio = 7107;
