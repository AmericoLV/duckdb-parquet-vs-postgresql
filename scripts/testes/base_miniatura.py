"""Base da Receita em miniatura, usada pelos testes de ponta a ponta.

Monta um "Base de Dados.zip" falso, com o mesmo formato do verdadeiro (zip com
zips dentro, CSV sem cabeçalho, ";", aspas, Latin-1). Cada linha testa uma regra:

  11111111/0001  CNAE 4781400 como principal, com 2 CNAEs secundárias; 2 sócios
                 com o país vazio (viram 105); SIMPLES repetido
  11111111/0002  4781400 só como secundária (filial da mesma empresa): NÃO entra
  11111111/0003  filial com 4781400 como principal: repete os dados da empresa
  22222222/0001  4781400 aparece só no telefone: NÃO entra
  33333333/0001  empresa ausente do arquivo Empresas: sai do recorte, com a
                 CNAE secundária dele
  44444444/0001  aspas no nome, data impossível, motivo 32 sem descrição,
                 porte 07 fora do domínio, opção do SIMPLES em branco,
                 sócio pessoa jurídica com o país vazio (vira 105)
  55555555/0001  quebra de linha dentro do complemento, CNAE secundária
                 repetida, capital social inválido, sem registro no SIMPLES
  AB12CD34/0001  CNPJ alfanumérico (julho/2026), estabelecimento no exterior
                 sem país (fica nulo), sócio estrangeiro com país e sócio
                 estrangeiro sem país (fica nulo)
Os estabelecimentos do Brasil vêm com o país vazio, como na Receita: viram 105.
"""
import contextlib
import importlib
import io
import sys
import zipfile
from pathlib import Path

PASTA_SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PASTA_SCRIPTS))
sys.dont_write_bytecode = True


def registro(campos):
    return ";".join('"' + valor.replace('"', '""') + '"' for valor in campos)


def estabelecimento(basico, ordem, dv, principal, secundarias="", mudar=None):
    campos = [basico, ordem, dv, "1", "LOJA", "02", "20200101", "00", "", "", "20200101", principal,
              secundarias, "RUA", "DAS FLORES", "10", "", "CENTRO", "01001000", "SP", "7107", "11",
              "12345678", "", "", "", "", "", "", ""]
    for indice, valor in (mudar or {}).items():
        campos[indice] = valor
    return registro(campos)


BASE = {
    "Estabelecimentos0.zip": [
        estabelecimento("11111111", "0001", "11", "4781400", "4782201,4772500"),
        estabelecimento("11111111", "0002", "22", "4712100", "4781400,4789099",
                        {3: "2", 4: "LOJA A FILIAL", 5: "08", 7: "01"}),
        estabelecimento("11111111", "0003", "88", "4781400", "", {3: "2", 4: "LOJA A FILIAL 2"}),
        estabelecimento("22222222", "0001", "33", "5611203", "", {4: "LANCHONETE", 22: "4781400"}),
        estabelecimento("33333333", "0001", "44", "4781400", "4782201"),
        estabelecimento("44444444", "0001", "55", "4781400", "",
                        {4: 'LOJA "ASPAS"', 5: "04", 6: "20230231", 7: "32"}),
        estabelecimento("55555555", "0001", "66", "4781400", "4782201,4782201", {16: "SALA 1\nFUNDOS"}),
    ],
    "Estabelecimentos1.zip": [estabelecimento("AB12CD34", "0001", "77", "4781400", "",
                                              {8: "MIAMI", 18: "", 19: "EX", 20: "9707"})],
    "Empresas0.zip": [registro(c) for c in (
        ("11111111", "LOJA A LTDA", "2062", "49", "1000,50", "01", ""),
        ("22222222", "LANCHONETE LTDA", "2062", "49", "500,00", "01", ""),
        ("44444444", "EMPRESARIO X", "2135", "50", "0,00", "07", ""),
        ("55555555", "LOJA QUEBRA ME", "2135", "50", "abc", "05", ""),
        ("AB12CD34", "EMPRESA ALFA", "2062", "49", "10,00", "03", ""),
        ("11111111", "DUPLICADA", "2062", "49", "1,00", "01", ""),
    )],
    "Simples.zip": [registro(c) for c in (
        ("11111111", "S", "20200101", "00000000", "N", "00000000", "00000000"),
        ("44444444", "", "00000000", "00000000", "", "00000000", "00000000"),
        ("11111111", "N", "20210101", "00000000", "N", "00000000", "00000000"),
        ("AB12CD34", "S", "20240101", "00000000", "S", "20240101", "00000000"),
    )],
    "Socios0.zip": [registro(c) for c in (
        ("11111111", "2", "FULANO", "***111111**", "49", "20200101", "", "", "", "00", "4"),
        ("11111111", "2", "BELTRANA", "***222222**", "22", "20200101", "", "", "", "00", "5"),
        ("22222222", "2", "NAO ENTRA", "***444444**", "49", "20200101", "", "", "", "00", "4"),
        ("44444444", "2", "DONO X", "***333333**", "50", "20190101", "", "", "", "00", "3"),
        ("AB12CD34", "3", "FOREIGN INC", "", "37", "20240101", "249", "", "", "00", "0"),
        ("AB12CD34", "3", "SEM PAIS SA", "", "37", "20240101", "", "", "", "00", "0"),
        ("44444444", "1", "HOLDING X LTDA", "12345678000199", "22", "20190101", "", "", "", "00", "0"),
    )],
    "Cnaes.zip": [registro(c) for c in (
        ("4781400", "Comércio varejista de artigos do vestuário e acessórios"),
        ("4782201", "Comércio varejista de calçados"),
        ("4772500", "Comércio varejista de cosméticos"),
        ("4712100", "Minimercados"),
        ("5611203", "Lanchonetes"),
        ("4789099", "Comércio varejista de outros produtos"),
    )],
    "Motivos.zip": [registro(("00", "SEM MOTIVO")), registro(("01", "EXTINCAO"))],
    "Municipios.zip": [registro(("7107", "SAO PAULO")), registro(("9707", "EXTERIOR"))],
    "Naturezas.zip": [registro(("2062", "Sociedade Empresária Limitada")),
                      registro(("2135", "Empresário (Individual)"))],
    "Paises.zip": [registro(("105", "BRASIL")), registro(("249", "ESTADOS UNIDOS"))],
    "Qualificacoes.zip": [registro(c) for c in (("00", "Não informada"), ("22", "Sócio"),
                                                 ("37", "Sócio PJ no exterior"), ("49", "Sócio-Administrador"),
                                                 ("50", "Empresário"))],
}


def montar_zip(caminho, sem=()):
    """Grava o zip falso; `sem` tira arquivos (para testar a conferência do zip)."""
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as externo:
        for nome, linhas in BASE.items():
            if nome in sem:
                continue
            interno = io.BytesIO()
            with zipfile.ZipFile(interno, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(nome.replace(".zip", ".CSV"), ("\n".join(linhas) + "\n").encode("latin-1"))
            externo.writestr(nome, interno.getvalue())


def script(nome):
    """Importa um dos scripts numerados (ex.: '1_gerar_recorte'), cujo nome começa com número."""
    return importlib.import_module(nome)


def rodar_recorte(*argumentos):
    """Roda a linha de comando da etapa 1 sem poluir a saída dos testes; devolve o código de saída."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return script("1_gerar_recorte").main([str(a) for a in argumentos])


def recorte_miniatura(raiz):
    """Monta o zip falso em `raiz` e gera o recorte dele em raiz\\dados\\csv, como na
    pasta do TCC. Devolve a pasta dos CSVs."""
    montar_zip(raiz / "Base de Dados.zip")
    pasta = raiz / "dados" / "csv"
    if rodar_recorte("--zip", raiz / "Base de Dados.zip", "--saida", pasta) != 0:
        raise RuntimeError("o recorte da base em miniatura falhou")
    return pasta


@contextlib.contextmanager
def silencio():
    """Esconde as mensagens de progresso das etapas durante os testes."""
    with contextlib.redirect_stdout(io.StringIO()):
        yield
