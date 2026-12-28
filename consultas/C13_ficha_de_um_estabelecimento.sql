-- C13 Ficha de um estabelecimento (todas as colunas)
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: cnpj_basico e cnpj_ordem (filtro, chave primária)
SELECT *
FROM estabelecimento_empresarial
WHERE cnpj_basico = '45242914' AND cnpj_ordem = '0001';
