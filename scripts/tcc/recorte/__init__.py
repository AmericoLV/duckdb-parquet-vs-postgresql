"""Geração do recorte por CNAE da base CNPJ da Receita Federal (etapa 1).

Cada módulo cuida de uma parte. A ordem dos passos está em pipeline.py e a
linha de comando é o scripts\\1_gerar_recorte.py. As colunas de cada CSV ficam
em tcc\\esquema.py, porque são o contrato com os dois bancos.

  config.py .................... CNAE padrão, domínios das regras CHECK e
                                 arquivos da Receita
  erros.py ..................... ErroRecorte, o erro que a linha de comando mostra
  leitura.py ................... leitura do zip da Receita (zip dentro de zip)
  conversao.py ................. datas, códigos e capital social
  estruturas.py ................ estruturas compactas para milhões de CNPJs
  filtro.py .................... quais CNAEs entram no recorte
  saida.py ..................... gravação dos CSVs e mensagens de progresso
  relatorio.py ................. contagem dos tratamentos e relatorio_recorte.txt
  passo_codigos.py ............. tabelas de códigos (natureza, país, município...)
  passo1_estabelecimentos.py ... passo 1: estabelecimentos com o CNAE
  passo2_simples.py ............ passo 2: SIMPLES e MEI das empresas
  passo3_empresas.py ........... passo 3: empresas
  passo4_socios.py ............. passo 4: sócios
  consistencia.py .............. tira estabelecimentos sem empresa
  passo5_juntar.py ............. passo 5: estabelecimento + empresa e faz_parte
  pipeline.py .................. a ordem dos passos
"""
