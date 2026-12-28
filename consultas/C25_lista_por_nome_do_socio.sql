-- C25 Estabelecimentos ligados a um sócio de nome dado
-- Grupo: Listas de estabelecimentos
-- Filtro e agregação: socio: nome_socio (filtro); faz_parte: cnpj_basico e cnpj_ordem (semijunção)
SELECT e.cnpj_basico, e.cnpj_ordem, e.cnpj_dv, e.razao_social, e.nome_fantasia,
       e.situacao_cadastral, e.uf, e.municipio
FROM estabelecimento_empresarial e
WHERE EXISTS (SELECT 1
              FROM faz_parte f
              JOIN socio s ON s.id = f.socio_id
              WHERE f.cnpj_basico = e.cnpj_basico
                AND f.cnpj_ordem = e.cnpj_ordem
                AND s.nome_socio = 'AZZAS 2154 S.A');
