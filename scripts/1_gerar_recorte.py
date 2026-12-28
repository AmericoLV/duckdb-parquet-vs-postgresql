r"""
TCC - Etapa 1: recorte por CNAE da base CNPJ da Receita Federal
===============================================================

O que entra no recorte (as tabelas seguem o modelo conceitual,
documentacao\tcc\figuras\figura2_modelo_conceitual.png)
  estabelecimento_empresarial ..... cada estabelecimento que tem o CNAE como
                                    principal, em todas as
                                    situações cadastrais, JÁ com os dados da
                                    empresa e as colunas do SIMPLES e do MEI (Obs. C)
  estabelecimento_cnae_secundaria . cada CNAE secundária desses estabelecimentos,
                                    uma por linha (Obs. B)
  socio ........................... todos os sócios dessas empresas
  faz_parte ....................... liga cada sócio aos estabelecimentos da
                                    empresa dele (relacionamento N:N "faz parte")
  tabelas de códigos .............. completas (natureza jurídica,
                                    qualificação, país, município, CNAE, motivo)
  Fica de fora o estabelecimento que tem o CNAE só como secundária, inclusive
  as filiais dessas empresas.

Tratamentos (cada um é contado no relatorio_recorte.txt)
  - Texto: Latin-1 vira UTF-8; o caractere nulo (0x00) é removido.
  - Datas AAAAMMDD viram AAAA-MM-DD; "00000000", vazio e data impossível viram nulo.
  - Capital social "1000,50" vira 1000.50.
  - Campo vazio vira nulo; código obrigatório (NOT NULL) vazio vira 0.
  - Código usado nos dados mas ausente da tabela da Receita (ex.: motivo 32)
    entra na tabela de códigos com a descrição "CÓDIGO SEM DESCRIÇÃO NA TABELA
    DA RECEITA". Sem isso, o banco recusaria as chaves estrangeiras.
  - Valor fora de uma regra CHECK do banco (ex.: porte 7) vira nulo.
  - Opção do SIMPLES/MEI em branco ("outros", no dicionário) vira nulo.
  - CNAEs secundárias: a lista da Receita ("4782201,4772500") vira uma linha
    por código; a CNAE repetida no mesmo estabelecimento entra uma vez só.
  - País vazio do sócio pessoa jurídica ou física vira 105 (Brasil): a Receita
    só preenche o país do sócio de origem estrangeira. O sócio estrangeiro
    (identificador 3) sem país continua nulo.
  - País vazio do estabelecimento do Brasil vira 105. O estabelecimento no
    exterior (UF EX, município 9707) sem país continua nulo.
  - Estabelecimento cuja empresa não está no arquivo Empresas sai do recorte,
    com as CNAEs secundárias dele.
  - Cada sócio ganha um id sequencial, o mesmo nos dois bancos.

"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # não grava __pycache__ dentro da pasta do TCC

from tcc import caminhos  # noqa: E402
from tcc.erros import ErroTCC  # noqa: E402
from tcc.esquema import ARQUIVO_CONTAGENS  # noqa: E402
from tcc.recorte import config  # noqa: E402
from tcc.recorte.filtro import FiltroCnae  # noqa: E402
from tcc.recorte.pipeline import gerar, so_juntar  # noqa: E402


def recorte_completo(pasta):
    """True se a pasta já tem um recorte completo de verdade (não um teste com --limite)."""
    arquivo = pasta / ARQUIVO_CONTAGENS
    if not arquivo.is_file():
        return False
    try:
        return not json.loads(arquivo.read_text(encoding="utf-8")).get("limite")
    except (ValueError, OSError):
        return True  # na dúvida, protege


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Etapa 1: gera o recorte por CNAE da base CNPJ (CSVs prontos para os dois bancos).")
    ap.add_argument("--zip", type=Path, help=f"zip da Receita (padrão: {caminhos.ZIP_RECEITA})")
    ap.add_argument("--cnae", default=config.CNAE_PADRAO,
                    help="código(s) CNAE separados por vírgula, ou prefixo (47 = divisão 47). Padrão: 4781400")
    ap.add_argument("--saida", type=Path,
                    help="pasta de saída (padrão: dados\\csv; outro CNAE: dados\\csv_<cnae>)")
    ap.add_argument("--limite", type=int, help="lê só as N primeiras linhas de cada arquivo (teste rápido)")
    ap.add_argument("--so-juntar", action="store_true",
                    help="só o passo 5 (estabelecimento_empresarial e faz_parte), a partir dos CSVs "
                         "intermediários de uma geração anterior, sem reler o zip")
    ap.add_argument("--sobrescrever", action="store_true",
                    help="confirma que um recorte completo já existente na pasta de saída pode ser apagado")
    args = ap.parse_args(argv)

    try:
        filtro = FiltroCnae(args.cnae)
        if args.so_juntar:
            so_juntar(args.saida or caminhos.pasta_recorte(filtro.nome))
            return 0
        caminho_zip = config.localizar_zip(args.zip)
        pasta = args.saida or caminhos.pasta_recorte(filtro.nome, teste=bool(args.limite))
        if recorte_completo(pasta) and not args.sobrescrever:
            raise ErroTCC(
                f"{pasta} já tem um recorte completo, que seria APAGADO e gerado de novo (cerca de 9 min). "
                "Se é isso mesmo, rode de novo com --sobrescrever; para um teste, use --limite.")
        gerar(caminho_zip, filtro, pasta, args.limite)
    except ErroTCC as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
