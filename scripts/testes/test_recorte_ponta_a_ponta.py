"""Etapa 1 de ponta a ponta, com a base da Receita em miniatura (base_miniatura.py).

Roda a geração inteira em poucos segundos e confere cada regra do recorte.
"""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from base_miniatura import montar_zip, rodar_recorte

from tcc.recorte.config import SEM_DESCRICAO


def ler(pasta, tabela):
    with open(pasta / f"{tabela}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TestPontaAPonta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        cls.zip = raiz / "Base de Dados.zip"
        montar_zip(cls.zip)
        cls.pasta = raiz / "dados"
        cls.codigo = rodar_recorte("--zip", cls.zip, "--saida", cls.pasta)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def estab(self):
        return {(e["cnpj_basico"], e["cnpj_ordem"]): e for e in ler(self.pasta, "estabelecimento_empresarial")}

    def test_terminou(self):
        self.assertEqual(self.codigo, 0)
        self.assertTrue((self.pasta / "contagens.json").is_file())

    def test_quem_entra_no_recorte(self):
        # 11111111/0002 tem o 4781400 só como secundária: fica de fora
        self.assertEqual(sorted(self.estab()), [("11111111", "0001"), ("11111111", "0003"),
                                               ("44444444", "0001"), ("55555555", "0001"),
                                               ("AB12CD34", "0001")])

    def test_dados_da_empresa_e_simples(self):
        e = self.estab()
        loja = e[("11111111", "0001")]
        self.assertEqual((loja["razao_social"], loja["capital_social"], loja["porte_empresa"]),
                         ("LOJA A LTDA", "1000.50", "1"))  # a empresa repetida não substitui a primeira
        self.assertEqual((loja["opcao_simples"], loja["data_opcao_simples"], loja["data_exclusao_simples"],
                          loja["opcao_mei"]), ("true", "2020-01-01", "", "false"))
        self.assertEqual(e[("11111111", "0003")]["razao_social"], "LOJA A LTDA")
        self.assertEqual(e[("AB12CD34", "0001")]["opcao_mei"], "true")
        self.assertEqual(e[("55555555", "0001")]["opcao_simples"], "")  # sem registro no Simples

    def test_tratamentos(self):
        x = self.estab()[("44444444", "0001")]
        self.assertEqual(x["nome_fantasia"], 'LOJA "ASPAS"')
        self.assertEqual((x["situacao_cadastral"], x["data_situacao_cadastral"]), ("4", ""))
        self.assertEqual((x["motivo_situacao_cadastral"], x["porte_empresa"], x["opcao_simples"]), ("32", "", ""))
        q = self.estab()[("55555555", "0001")]
        self.assertEqual((q["complemento"], q["capital_social"]), ("SALA 1\nFUNDOS", ""))

    def test_cnae_secundaria(self):
        # uma linha por CNAE secundária, na ordem da Receita, sem repetição no mesmo estabelecimento;
        # a do estabelecimento sem empresa (33333333/0001) sai junto com ele
        linhas = [(c["cnpj_basico"], c["cnpj_ordem"], c["codigo_cnae"])
                  for c in ler(self.pasta, "estabelecimento_cnae_secundaria")]
        self.assertEqual(linhas, [("11111111", "0001", "4782201"), ("11111111", "0001", "4772500"),
                                  ("55555555", "0001", "4782201")])
        self.assertNotIn("cnae_fiscal_secundaria", next(iter(self.estab().values())))

    def test_pais_do_estabelecimento(self):
        # país vazio vira 105 no estabelecimento do Brasil; o do exterior sem país fica nulo
        paises = {chave: e["pais"] for chave, e in self.estab().items()}
        self.assertEqual(paises, {("11111111", "0001"): "105", ("11111111", "0003"): "105",
                                  ("44444444", "0001"): "105", ("55555555", "0001"): "105",
                                  ("AB12CD34", "0001"): ""})

    def test_socios_e_faz_parte(self):
        socios = ler(self.pasta, "socio")
        self.assertEqual([(s["id"], s["nome_socio"]) for s in socios],
                         [("1", "FULANO"), ("2", "BELTRANA"), ("3", "DONO X"), ("4", "FOREIGN INC"),
                          ("5", "SEM PAIS SA"), ("6", "HOLDING X LTDA")])
        self.assertNotIn("cnpj_basico", socios[0])
        # país vazio vira 105 no sócio pessoa física ou jurídica; o estrangeiro sem país fica nulo
        self.assertEqual([s["pais"] for s in socios], ["105", "105", "105", "249", "", "105"])
        vinculos = sorted((f["socio_id"], f["cnpj_basico"], f["cnpj_ordem"]) for f in ler(self.pasta, "faz_parte"))
        self.assertEqual(vinculos, [("1", "11111111", "0001"), ("1", "11111111", "0003"),
                                    ("2", "11111111", "0001"), ("2", "11111111", "0003"),
                                    ("3", "44444444", "0001"), ("4", "AB12CD34", "0001"),
                                    ("5", "AB12CD34", "0001"), ("6", "44444444", "0001")])

    def test_codigo_sem_descricao(self):
        motivos = {m["codigo"]: m["descricao"] for m in ler(self.pasta, "motivo_situacao_cadastral")}
        self.assertEqual(motivos, {"0": "SEM MOTIVO", "1": "EXTINCAO", "32": SEM_DESCRICAO})

    def test_contagens_conferem_com_os_csvs(self):
        contagens = json.loads((self.pasta / "contagens.json").read_text(encoding="utf-8"))
        for tabela, linhas in contagens["tabelas"].items():
            self.assertEqual(len(ler(self.pasta, tabela)), linhas, tabela)

    def test_relatorio(self):
        texto = (self.pasta / "relatorio_recorte.txt").read_text(encoding="utf-8")
        for trecho in ("registro com aspas dentro de um campo (lido pelo leitor CSV completo) = 1",
                       "registro com quebra de linha dentro de um campo (linhas juntadas) = 1",
                       "CNAE secundária repetida no mesmo estabelecimento (entrou uma vez) = 1",
                       "estabelecimentos sem empresa no arquivo Empresas, removidos: 1 "
                       "(com 1 linhas de CNAE secundária)",
                       "data impossível virou nulo: data_situacao_cadastral = 1",
                       "valor fora do domínio virou nulo: porte_empresa = 1",
                       "capital social inválido virou nulo = 1",
                       "empresa repetida no arquivo Empresas (ficou o primeiro registro) = 1",
                       "empresa repetida no arquivo Simples (ficou o primeiro registro) = 1",
                       "opção em branco (\"outros\" no dicionário) virou nulo: opcao_simples = 1",
                       "país vazio em sócio pessoa jurídica ou física virou 105 (BRASIL) = 4",
                       "país vazio em estabelecimento do Brasil virou 105 (BRASIL) = 5",
                       "CNAE principal: 4781400",
                       "motivo_situacao_cadastral: 32 (1 linhas)"):
            self.assertIn(trecho, texto)
        self.assertRegex(texto, r"com o CNAE só como secundária \.+ +1  \(ficam de fora\)")
        # a composição conta o que foi lido, antes de tirar o estabelecimento sem empresa
        self.assertRegex(texto, r"com alguma CNAE secundária \.+ +3  \(50\.0%\)")
        self.assertRegex(texto, r"CNAEs secundárias, no total \.+ +4  \(0,67 por estabelecimento\)")
        self.assertRegex(texto, r"estabelecimento_cnae_secundaria +3\n")

    def test_sem_arquivos_temporarios(self):
        sobras = [p.name for p in self.pasta.iterdir() if p.suffix in (".tmp", ".parcial")]
        self.assertEqual(sobras, [])
        self.assertFalse((self.pasta / "empresa.csv").exists())

    def test_nao_apaga_recorte_completo_sem_confirmacao(self):
        antes = (self.pasta / "contagens.json").read_bytes()
        self.assertEqual(rodar_recorte("--zip", self.zip, "--saida", self.pasta), 1)
        self.assertEqual((self.pasta / "contagens.json").read_bytes(), antes)

    def test_so_juntar_sem_intermediarios_nao_mexe_em_nada(self):
        self.assertEqual(rodar_recorte("--so-juntar", "--saida", self.pasta), 1)
        self.assertTrue((self.pasta / "contagens.json").is_file())


class TestZipIncompleto(unittest.TestCase):
    def test_para_antes_de_gravar(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            montar_zip(raiz / "base.zip", sem=("Socios0.zip",))
            self.assertEqual(rodar_recorte("--zip", raiz / "base.zip", "--saida", raiz / "dados"), 1)
            self.assertEqual(list((raiz / "dados").glob("*.csv")), [])


if __name__ == "__main__":
    unittest.main()
