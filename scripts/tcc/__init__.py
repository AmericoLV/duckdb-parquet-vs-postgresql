r"""Biblioteca usada pelos scripts do TCC (scripts\1_... a scripts\6_... e scripts\medir_tcc.py).

Os scripts só leem os argumentos da linha de comando e chamam estas funções.
Cada assunto fica num módulo, e nenhum módulo repete o que outro já faz.

  caminhos.py .......... onde fica cada pasta e arquivo do TCC (o único lugar)
  erros.py ............. ErroTCC, o erro que o script mostra antes de parar
  formato.py ........... números no formato brasileiro (1.234.567)
  esquema.py ........... as 10 tabelas, as colunas de cada uma e o contagens.json:
                         o contrato entre o recorte e os dois bancos
  medicao.py ........... tempo, memória, processador e disco de um processo
  banco_postgresql.py .. psql e criação do banco PostgreSQL (etapa 2)
  banco_duckdb.py ...... duckdb.exe e criação do banco DuckDB/Parquet (etapa 3)
  conferencia.py ....... confere que os dois bancos têm os mesmos dados (etapa 4)
  consultas.py ......... as consultas do benchmark: pgbench, duckdb.exe com .timer,
                         ciclo a frio com o RAMMap e conferência dos resultados (etapas 5 e 6)
  sessao.py ............ a sessão de medição (medir_tcc.py): turbo do processador,
                         edição rápida da janela, estatísticas do servidor na carga e
                         configuração do PostgreSQL na sessão
  recorte\ ............. geração do recorte a partir do zip da Receita (etapa 1),
                         um arquivo por passo (lista em recorte\__init__.py)

Só usa a biblioteca padrão do Python 3.13: não precisa de pip. Os programas externos
são o psql e o pgbench (vêm com o PostgreSQL), o ferramentas\duckdb.exe e, só nas
medições a frio, o ferramentas\RAMMap64.exe. A sessão de medição usa também o
powercfg, que vem com o Windows, para desligar e religar o turbo.
"""
