# DuckDB/Parquet vs. PostgreSQL

**Benchmark de desempenho como camada de dados para visualização em ambientes de data lake e BI**

[![Testes](https://github.com/AmericoLV/duckdb-parquet-vs-postgresql/actions/workflows/testes.yml/badge.svg)](https://github.com/AmericoLV/duckdb-parquet-vs-postgresql/actions/workflows/testes.yml)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17.11-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![DuckDB 1.5.6](https://img.shields.io/badge/DuckDB-1.5.6-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Apache Parquet](https://img.shields.io/badge/Apache%20Parquet-colunar-50ABF1)](https://parquet.apache.org/)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

Código, consultas e medições do Trabalho de Conclusão de Curso de **Américo Lucas Pereira Vilefort**, no curso
de Sistemas de Informação da Universidade Federal dos Vales do Jequitinhonha e Mucuri (UFVJM), em Diamantina,
com orientação do professor Áthila Rocha Trindade.

O trabalho compara duas formas de montar a camada de dados que alimenta os painéis de um ambiente de BI: o
**PostgreSQL 17**, banco relacional que grava os dados por linhas e garante a integridade e as transações, e o
**DuckDB 1.5.6** lendo arquivos **Apache Parquet** por meio de views, como num data lake. A comparação vale para
consultas de leitura sobre uma base carregada em lote, que é o uso típico da visualização de dados.

> **English summary.** This repository holds the code, queries and measurements of an undergraduate thesis
> (UFVJM, Brazil) that benchmarks DuckDB reading Parquet files against PostgreSQL as the data layer for BI
> dashboards. The data are Brazil's open company registry (CNPJ): 3.7 million establishments and 11.5 million
> rows. Both systems get the same memory (2 GB), the same parallelism (8 threads) and the same text collation,
> and the database build and 25 analytical queries run once cold and twenty times warm.

## Sumário

- [A comparação](#a-comparação)
- [Principais resultados](#principais-resultados)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Requisitos](#requisitos)
- [Como reproduzir](#como-reproduzir)
- [Medições](#medições)
- [Documentação](#documentação)
- [Como citar](#como-citar)
- [Licença](#licença)

## A comparação

| | PostgreSQL 17.11 | DuckDB 1.5.6 com Parquet |
|---|---|---|
| Onde ficam os dados | Tabelas gravadas por linhas, em páginas de 8 kB | Um arquivo Parquet por tabela, gravado por colunas, com compressão Snappy |
| Integridade | 10 chaves primárias, 11 chaves estrangeiras e 5 restrições CHECK | Garantida pelo ETL e conferida contra o PostgreSQL |
| Índices para as consultas | 24, nas colunas usadas como filtro ou como parâmetro de agregação | Nenhum: só o menor e o maior valor de cada grupo de linhas |
| Memória | 2 GB: `shared_buffers = 2GB`, `work_mem = 256MB`, `maintenance_work_mem = 2047MB` | 2 GiB: `memory_limit = '2GiB'` |
| Paralelismo | Processo principal e até 7 auxiliares por consulta e por criação de índice | 8 threads |
| Comparação de textos | Banco criado com a ordenação C, que compara byte a byte | Byte a byte, o padrão |

- **Base:** dados abertos do CNPJ, publicados pela Receita Federal, edição de agosto de 2026, recortados pelos
  estabelecimentos cuja atividade principal é a subclasse CNAE 4781-4/00 (comércio varejista de artigos do
  vestuário e acessórios). São 3.712.955 estabelecimentos e 11.485.614 linhas em 10 tabelas, 1,06 GB em CSV.
- **Mesmos dados nos dois bancos:** um único processo de ETL gera os CSVs que alimentam os dois bancos, e uma
  conferência compara 156 resumos de coluna.
- **Consultas:** 25 consultas somente de leitura, com o mesmo texto SQL nos dois bancos: agregações de um painel
  de indicadores, buscas pontuais e listas de estabelecimentos com filtros. Antes das medições, uma conferência
  confirma que as 25 devolvem o mesmo resultado nos dois bancos.
- **Medição:** a construção da base e cada consulta rodam 1 vez a frio e 20 vezes a quente, depois de uma
  execução de aquecimento. A frio, o serviço do PostgreSQL é parado, o cache do Windows é esvaziado com o RAMMap
  e o serviço volta. O PostgreSQL é medido pelo pgbench, e o DuckDB, pelo cronômetro do programa de linha de
  comando. O turbo do processador fica desligado em todas as medições.

## Principais resultados

Sessão de medição de 28/12/2026, num notebook com Intel Core i5-1135G7 (4 núcleos e 8 threads, 2,4 GHz),
12 GB de memória, SSD NVMe e Windows 11.

| Medida | PostgreSQL | DuckDB com Parquet | PostgreSQL ÷ DuckDB |
|---|---:|---:|---:|
| Construção completa, a quente (mediana de 20) | 101,1 s | 11,5 s | 8,8 |
| Construção completa, a frio | 97,4 s | 12,3 s | 7,9 |
| Espaço em disco | 1,64 GB | 0,39 GB | 4,2 |
| Espaço em disco, com os índices das consultas | 2,15 GB | 0,39 GB | 5,5 |
| Soma das 25 consultas a quente (medianas) | 27,6 s | 4,9 s | 5,7 |
| Soma das 25 consultas a frio | 69,8 s | 6,0 s | 11,6 |
| Consultas em que foi o mais rápido, a quente | 6 | 18 | |
| Consultas em que foi o mais rápido, a frio | 3 | 22 | |

Na C20, a quente, o teste de Mann-Whitney não indicou diferença entre os bancos (p = 0,22), e ela não foi
contada para nenhum dos dois.

- **Agregações:** o DuckDB foi mais rápido em todas, de 4,53 a 21,3 vezes a quente.
- **Buscas pontuais e listas com filtros muito seletivos:** o PostgreSQL foi de 6,49 a 288 vezes mais rápido a
  quente, porque os índices levam direto às poucas linhas procuradas.
- **A frio:** no DuckDB, a leitura no disco acrescentou no máximo 95 ms por consulta. No PostgreSQL, a C01, que
  percorre a tabela pela ordem do índice da chave primária, passou de 3,1 s a quente para 25,3 s a frio.
- **Construção:** no PostgreSQL, 45% do tempo foi para criar e validar as chaves, que são o custo das garantias
  de integridade que a configuração com Parquet não oferece.

<p align="center">
  <img src="documentacao/tcc/figuras/figura4_construcao_por_etapa.png" width="720"
       alt="Tempo de construção da base, por etapa, no PostgreSQL e no DuckDB">
</p>

<p align="center">
  <img src="documentacao/tcc/figuras/figura8_consultas_quente.png" width="620"
       alt="Tempo de resposta das 25 consultas a quente, em escala logarítmica">
</p>

## Estrutura do repositório

```text
bancos/
  postgresql/    00_configurar_servidor.sql (memória e paralelismo do servidor), 01_criar_tabelas.sql,
                 02_criar_chaves.sql e 03_criar_indices.sql (os 24 índices das consultas)
  duckdb/        01_gerar_parquet.sql, 02_criar_views.sql e abrir_duckdb.bat (abre o banco no navegador)
consultas/       as 25 consultas do benchmark (C01 a C25), um arquivo .sql por consulta
scripts/         um script por etapa, a sessão de medição (medir_tcc.py), a biblioteca tcc e os testes
medicoes/        os arquivos da sessão de medição de 28/12/2026
documentacao/
  relatorios/    Relatórios 1 a 4 e os gráficos do Relatório 2
  tcc/           documento das consultas do benchmark e as figuras do TCC
  cnpj-dicionario de dados.pdf   leiaute dos dados abertos do CNPJ, publicado pela Receita Federal
dados/csv/       contagens.json e relatorio_recorte.txt, o recibo e o relatório do recorte
.github/
  workflows/     testes.yml, que roda os testes automáticos no GitHub Actions a cada envio
```

Os CSVs e os arquivos Parquet (1,5 GB), o zip da Receita (7,16 GB) e os programas externos não fazem parte do
repositório: os dados são gerados pelas etapas 1 a 3, e os programas são baixados nos endereços da seção
[Requisitos](#requisitos).

| Etapa | Script | O que faz | Duração |
|---|---|---|---|
| 1 | `scripts/1_gerar_recorte.py` | Lê o zip da Receita e grava os 10 CSVs do recorte | cerca de 9 min |
| 2 | `scripts/2_criar_banco_postgresql.py` | Cria o banco PostgreSQL com a ordenação C, carrega os CSVs, cria as chaves e coleta as estatísticas | cerca de 2 min |
| 3 | `scripts/3_criar_banco_duckdb.py` | Gera os arquivos Parquet e as views do DuckDB | cerca de 15 s |
| 4 | `scripts/4_conferir_bancos.py` | Confere que os dois bancos guardam os mesmos dados | cerca de 8 s |
| 5 | `scripts/5_preparar_consultas_postgresql.py` | Cria os 24 índices das consultas e confere a configuração do servidor | cerca de 1 min |
| 6 | `scripts/6_medir_consultas.py` | Mede as consultas a quente ou a frio, ou só confere os resultados | 12 min a quente e 11 min a frio |
| Sessão | `scripts/medir_tcc.py` | Faz todas as medições do TCC: as etapas 2 a 6, a frio e a quente, com o turbo desligado | cerca de 1 h 15 min |

## Requisitos

- **Windows 11, 64 bits.** As medições usam a API do Windows (memória, processador e disco de cada processo), o
  `powercfg` (turbo do processador), o RAMMap e o serviço `postgresql-x64-17`.
- **Python 3.13**, só com a biblioteca padrão: não é preciso instalar pacotes.
- **PostgreSQL 17**, com o `psql` e o `pgbench`, instalado como o serviço `postgresql-x64-17`.
- **DuckDB 1.5.6**, programa de linha de comando: baixe o `duckdb_cli-windows-amd64.zip` da
  [página da versão](https://github.com/duckdb/duckdb/releases/tag/v1.5.6) e ponha o `duckdb.exe` em
  `ferramentas/`.
- **RAMMap 1.64**, da Microsoft, só para as medições a frio: baixe da
  [página do Sysinternals](https://learn.microsoft.com/sysinternals/downloads/rammap) e ponha o `RAMMap64.exe`
  em `ferramentas/`.
- **Dados:** os 37 arquivos compactados da edição de agosto de 2026 dos
  [dados abertos do CNPJ](https://dados.gov.br/dados/conjuntos-dados/cadastro-nacional-da-pessoa-juridica---cnpj),
  reunidos, sem descompactar, num único `Base de Dados.zip` em `dados/origem/`. Outro zip pode ser indicado com a
  opção `--zip` da etapa 1.

## Como reproduzir

Os comandos rodam no PowerShell, e os scripts funcionam a partir de qualquer pasta. Cada script mostra as suas
opções com `--help`.

```powershell
$py = "C:\caminho\do\Python313\python.exe"
cd scripts
& $py -B -m unittest discover -s testes -v     # testes automáticos (cerca de 3 s)
& $py 1_gerar_recorte.py --sobrescrever        # etapa 1
& $py 2_criar_banco_postgresql.py              # etapa 2 (pede a senha do postgres)
& $py 3_criar_banco_duckdb.py                  # etapa 3
& $py 4_conferir_bancos.py                     # etapa 4 (pede a senha do postgres)
& $py 5_preparar_consultas_postgresql.py       # etapa 5 (pede a senha do postgres)
& $py 6_medir_consultas.py --modo conferir     # confere os resultados das consultas
& $py 6_medir_consultas.py                     # etapa 6, a quente
```

Só a etapa 1 lê o zip da Receita. As etapas 2 e 3 leem os CSVs de `dados/csv` e recusam os CSVs de um recorte que
não terminou. Depois de refazer a etapa 2, refaça a etapa 5, porque apagar as tabelas apaga também os índices.

### Testes automáticos

Os testes usam uma base em miniatura, criada numa pasta temporária, e não precisam dos dados da Receita. Os 5
testes do PostgreSQL criam e apagam o banco `tcc_cnpj_teste` e só rodam quando pedidos, com
`$env:TCC_TESTE_POSTGRESQL = "1"` e a senha do postgres em `$env:PGPASSWORD`.

A cada envio ao GitHub, o [GitHub Actions](https://github.com/AmericoLV/duckdb-parquet-vs-postgresql/actions/workflows/testes.yml)
roda todos os testes, inclusive os do PostgreSQL, num Windows com o PostgreSQL 17 e o DuckDB 1.5.6, e falha se
algum teste for pulado. O DuckDB vem da página da versão e é conferido pelo SHA-256 do arquivo.

### Sessão de medição

As medições do TCC rodam numa sessão só, pelo `medir_tcc.py`, num PowerShell aberto como administrador, com os
outros programas fechados e o notebook na tomada:

```powershell
& $py medir_tcc.py                                  # pede a senha do postgres uma vez
& $py medir_tcc.py --a-partir-de consultas_quente   # continua de um passo, se a sessão parou
```

A sessão:

1. desliga o turbo do processador e a edição rápida da janela, que pausaria o script num clique;
2. aplica ao PostgreSQL a configuração do `00_configurar_servidor.sql`, reinicia o serviço e cria o banco
   `tcc_cnpj` com a ordenação C;
3. mede a construção a frio e a quente dos dois bancos: 1 construção a frio e 21 seguidas a quente, a primeira de
   aquecimento;
4. roda a conferência dos dados (etapa 4) e cria os índices (etapa 5);
5. confere os resultados das consultas e as mede a quente e a frio (etapa 6);
6. religa o turbo e deixa o serviço do PostgreSQL como estava.

Enquanto a sessão roda, não use o computador: o RAMMap esvazia a memória de todos os programas a cada execução a
frio.

### Ver os bancos

- **PostgreSQL:** no pgAdmin 4, em Servers, PostgreSQL 17, Databases, `tcc_cnpj`.
- **DuckDB:** dois cliques em `bancos/duckdb/abrir_duckdb.bat` abrem a DuckDB UI no navegador, com o banco em modo
  só leitura. Pela linha de comando, na pasta do projeto:
  `ferramentas\duckdb.exe -readonly bancos\duckdb\tcc_cnpj.duckdb`. As views leem `dados/parquet/<tabela>.parquet`
  a partir da pasta do projeto, que precisa ser a pasta atual.

## Medições

A pasta `medicoes` tem um arquivo para cada execução da sessão de 28/12/2026, das 15h35 às 16h46:

| Pasta | Conteúdo |
|---|---|
| `construcao/` | Índice das 44 construções (banco, modo, execução, início, segundos e memória livre) e o ambiente da sessão |
| `postgresql/` | Tempo de cada etapa de cada construção, as estatísticas do servidor de cada carga (volumes lidos e gravados, WAL, arquivos temporários e checkpoints) e o tempo e o tamanho de cada índice |
| `duckdb/` | Tempo, memória máxima, tempo de processador e volumes lidos e gravados de cada conversão para Parquet |
| `conferencia/` | Resultado da conferência dos dados dos dois bancos |
| `consultas/` | Tempos a quente e a frio, com os resumos (mediana, média, menor, maior e desvio-padrão), os registros do pgbench, a conferência dos resultados e os planos executados pelos dois bancos |

Cada medição tem um `_ambiente.txt` com o computador, o modo do turbo, as versões e a configuração dos dois bancos e
a memória livre.

## Documentação

- `documentacao/relatorios/Relatorio_01_construcao_da_base.docx`: a base de origem, o recorte, o modelo e as tabelas.
- `documentacao/relatorios/Relatorio_02_comportamento_no_computador.docx`: todas as medições, com tabelas e gráficos.
- `documentacao/relatorios/Relatorio_03_manual_do_desenvolvedor.docx`: os scripts, a biblioteca, o SQL, os testes e
  os arquivos de medição.
- `documentacao/relatorios/Relatorio_04_como_o_experimento_foi_conduzido.docx`: as etapas, as decisões e como ler os
  resultados.
- `documentacao/tcc/Consultas_do_benchmark.docx`: as 25 consultas, com o SQL e o objetivo de cada uma.

O texto do TCC entra no repositório depois da defesa.

## Como citar

VILEFORT, Américo Lucas Pereira. **DuckDB/Parquet vs. PostgreSQL**: código e medições do benchmark de desempenho
como camada de dados para visualização em ambientes de data lake e BI. [*S. l.*]: GitHub, 2026. Disponível em:
https://github.com/AmericoLV/duckdb-parquet-vs-postgresql.

O arquivo [`CITATION.cff`](CITATION.cff) tem os mesmos dados, no formato que o GitHub usa no botão "Cite this
repository".

## Licença

O código, os scripts SQL e as consultas estão sob a [licença MIT](LICENSE). Os dados vêm dos dados abertos do CNPJ,
publicados pela Receita Federal.

## Autor

**Américo Lucas Pereira Vilefort** · [LinkedIn](https://www.linkedin.com/in/americo-vilefort/) ·
[E-mail](mailto:americolucas2000@gmail.com)
