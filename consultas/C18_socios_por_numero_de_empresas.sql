-- C18 Sócios por número de empresas
-- Grupo: Sócios
-- Filtro e agregação: socio: nome_socio e cnpj_cpf_socio (agrupamento); faz_parte: cnpj_basico (contagem distinta)
SELECT empresas, COUNT(*) AS socios
FROM (SELECT s.nome_socio, s.cnpj_cpf_socio,
             COUNT(DISTINCT f.cnpj_basico) AS empresas
      FROM socio s
      JOIN faz_parte f ON f.socio_id = s.id
      GROUP BY s.nome_socio, s.cnpj_cpf_socio) t
GROUP BY empresas
ORDER BY empresas;
