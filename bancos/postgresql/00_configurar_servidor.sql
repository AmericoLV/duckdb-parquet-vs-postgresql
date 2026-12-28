-- ============================================================================
-- TCC - base CNPJ da Receita Federal (agosto/2026), recorte CNAE 4781-4/00
-- 00_configurar_servidor.sql  (PostgreSQL)
--
-- Configuração do PostgreSQL em toda a sessão de medição, da construção da
-- base às consultas: a mesma memória e o mesmo paralelismo do DuckDB (2 GB e
-- 8 linhas de execução). O scripts\medir_tcc.py roda este script antes da
-- primeira construção, depois de voltar à configuração de instalação
-- (ALTER SYSTEM RESET ALL), e reinicia o serviço. O
-- scripts\5_preparar_consultas_postgresql.py roda o script de novo, o que não
-- muda nada quando a configuração já está valendo.
--
-- O ALTER SYSTEM grava os valores no postgresql.auto.conf, na pasta de dados
-- do servidor. shared_buffers e max_worker_processes só passam a valer depois
-- de reiniciar o serviço postgresql-x64-17, o que exige um PowerShell de
-- administrador (Restart-Service postgresql-x64-17). Os demais valem logo após
-- o pg_reload_conf().
--
-- Dois pontos da configuração ficam em outros lugares:
--   - a ordenação dos textos: o banco tcc_cnpj é criado com LC_COLLATE 'C'
--     (scripts\tcc\banco_postgresql.py), que compara os textos byte a byte,
--     como o DuckDB;
--   - o número de processos auxiliares das quatro tabelas grandes
--     (parallel_workers), definido no 01_criar_tabelas.sql, porque as tabelas
--     são recriadas a cada construção.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Memória: 2 GB, o mesmo limite do DuckDB (memory_limit = '2GiB')
-- ----------------------------------------------------------------------------
-- cache de dados do servidor (o padrão de instalação é 128 MB)
ALTER SYSTEM SET shared_buffers = '2GB';
-- memória de cada ordenação ou tabela de hash das consultas, em cada processo
-- (padrão: 4 MB); com 256 MB, as ordenações e junções das consultas cabem na
-- memória, como no DuckDB
ALTER SYSTEM SET work_mem = '256MB';
-- memória de cada criação de índice, inclusive os das chaves primárias, e de
-- cada validação de chave estrangeira (padrão: 64 MB). Com 2 GB, a ordenação de
-- cada processo e as junções da construção cabem na memória, como no DuckDB. Na
-- criação de um índice em paralelo, cada processo ainda grava a sua parte das
-- chaves, já ordenada, num arquivo temporário, que o processo principal junta.
-- No Windows, o maior valor aceito é 2047 MB, 1 MB abaixo de 2 GB.
ALTER SYSTEM SET maintenance_work_mem = '2047MB';

-- ----------------------------------------------------------------------------
-- Paralelismo: até 8 linhas de execução, como as 8 threads do DuckDB
-- (o processo principal e até 7 auxiliares)
-- ----------------------------------------------------------------------------
ALTER SYSTEM SET max_parallel_workers_per_gather = 7;    -- auxiliares por consulta (padrão: 2)
ALTER SYSTEM SET max_parallel_maintenance_workers = 7;   -- auxiliares por criação de índice (padrão: 2)
ALTER SYSTEM SET max_parallel_workers = 8;               -- auxiliares no servidor inteiro (padrão: 8)
ALTER SYSTEM SET max_worker_processes = 8;               -- processos auxiliares do servidor (padrão: 8)

SELECT pg_reload_conf();
