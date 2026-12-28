-- C14 Estabelecimentos de uma empresa
-- Grupo: Painel de indicadores
-- Filtro e agregação: estabelecimento_empresarial: cnpj_basico (filtro, primeira coluna da chave primária)
SELECT cnpj_ordem, nome_fantasia, uf, municipio, situacao_cadastral
FROM estabelecimento_empresarial
WHERE cnpj_basico = '45242914'
ORDER BY cnpj_ordem;
