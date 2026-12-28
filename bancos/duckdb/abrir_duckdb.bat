@echo off
rem Abre o banco DuckDB do TCC no navegador (DuckDB UI), em modo so leitura.
rem As views leem dados\parquet\<tabela>.parquet a partir da pasta do TCC, por
rem isso o DuckDB roda com ela como pasta atual (duas pastas acima deste arquivo).
cd /d "%~dp0..\.."
echo Abrindo o banco DuckDB do TCC no navegador: http://localhost:4213
echo Deixe esta janela aberta enquanto usa o navegador. Para encerrar, feche esta janela.
echo.
"ferramentas\duckdb.exe" -cmd "SET memory_limit = '2GB'; ATTACH 'bancos/duckdb/tcc_cnpj.duckdb' AS tcc_cnpj (READ_ONLY); USE tcc_cnpj; CALL start_ui();"
