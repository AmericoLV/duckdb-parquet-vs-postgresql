r"""Sessão de medição (scripts\medir_tcc.py e tcc\sessao.py), sem servidor e sem administrador.

  - Leitura do modo do turbo na saída do powercfg, em português e em inglês.
  - Diferença entre duas leituras das estatísticas do servidor, no formato dos
    arquivos estatisticas_carga.
  - Índice das construções e leitura do total de um arquivo de tempos.
  - A edição rápida da janela pode ser desligada fora de um console sem erro.
  - O banco do PostgreSQL é criado com a ordenação C e recriado se tiver outra
    (com um psql falso, que só anota os comandos).
"""
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

import base_miniatura  # noqa: F401  (põe a pasta scripts no caminho de import)

import medir_tcc
from tcc import banco_postgresql, sessao
from tcc.erros import ErroTCC
from tcc.esquema import TABELAS

POWERCFG_PT = """GUID do Esquema de Energia: 381b4222-f694-41f0-9685-ff5bb260df2e  (Equilibrado)
  GUID de Subgrupos: 54533251-82be-4824-96c1-47b60b740d00  (Gerenciamento de energia do processador)
    GUID de Configuração de Energia: be337238-0d82-4146-a960-4f3749d470c7  (Modo de aumento de desempenho)
      Alias GUID: PERFBOOSTMODE
      Índice de Configurações Possíveis: 000
      Nome Amigável de Configuração Possível: Desabilitado
      Índice de Configurações Possíveis: 002
      Nome Amigável de Configuração Possível: Agressivo
    Índice de Configurações de Correntes Alternadas Atuais: 0x00000002
    Índice de Configurações de Correntes Contínuas Atuais: 0x00000001
"""
POWERCFG_EN = """Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)
    Power Setting GUID: be337238-0d82-4146-a960-4f3749d470c7  (Processor performance boost mode)
      Possible Setting Index: 000
      Possible Setting Friendly Name: Disabled
    Current AC Power Setting Index: 0x00000000
    Current DC Power Setting Index: 0x00000002
"""


class TestTurbo(unittest.TestCase):
    def test_le_tomada_e_bateria_nos_dois_idiomas(self):
        self.assertEqual(sessao.ler_modo_turbo(POWERCFG_PT), (2, 1))
        self.assertEqual(sessao.ler_modo_turbo(POWERCFG_EN), (0, 2))

    def test_saida_sem_os_valores(self):
        with self.assertRaises(ErroTCC):
            sessao.ler_modo_turbo("Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e")

    def test_descricao(self):
        self.assertEqual(sessao.descrever_turbo((0, 0)), "na tomada 0 (Desabilitado), na bateria 0 (Desabilitado)")


class TestEstatisticas(unittest.TestCase):
    def leitura(self, fator):
        valores = {("processo", "client backend/relation/normal", "lidos_bytes"): 1000 * fator,
                   ("processo", "client backend/relation/normal", "gravados_bytes"): 100 * fator,
                   ("processo", "client backend/relation/normal", "estendidos_bytes"): 0,
                   ("processo", "checkpointer/relation/normal", "lidos_bytes"): 0,
                   ("processo", "checkpointer/relation/normal", "gravados_bytes"): 10 * fator,
                   ("processo", "checkpointer/relation/normal", "estendidos_bytes"): 0}
        for medida in ("wal_bytes", "temporarios_bytes", "temporarios_arquivos", "checkpoints_por_tempo",
                       "checkpoints_pedidos"):
            valores[("servidor", "", medida)] = 5 * fator
        return valores

    def test_diferenca_e_formato(self):
        tabelas = {t: dict.fromkeys(("tabela_bytes", "indices_bytes", "total_bytes", "paginas_lidas",
                                     "paginas_achadas_no_cache", "leituras_sequenciais", "buscas_por_indice"), 1)
                   for t in TABELAS}
        linhas = sessao.linhas_estatisticas(self.leitura(1), self.leitura(3), tabelas, 999, "tcc_cnpj", 2947.44, 2921)
        por_chave = {(g, i, m): v for g, i, m, v, _ in linhas}
        self.assertEqual(por_chave[("servidor", "", "lidos_bytes")], 2000)
        self.assertEqual(por_chave[("servidor", "", "gravados_bytes")], 220)
        self.assertEqual(por_chave[("servidor", "", "wal_bytes")], 10)
        self.assertEqual(por_chave[("computador", "", "memoria_livre_antes_mb")], "2947.4")
        self.assertEqual(por_chave[("processo", "checkpointer/relation/normal", "gravados_bytes")], 20)
        # só os contadores que mudaram aparecem por processo
        self.assertNotIn(("processo", "checkpointer/relation/normal", "lidos_bytes"), por_chave)
        self.assertEqual(linhas[0][:3], ["servidor", "", "lidos_bytes"])
        self.assertEqual(linhas[-1], ["banco", "tcc_cnpj", "tamanho_bytes", 999, "pg_database_size"])
        self.assertEqual(sum(1 for g, *_ in linhas if g == "tabela"), 7 * len(TABELAS))


class TestIndice(unittest.TestCase):
    def test_indice_e_total(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            tempos = pasta / "tempos_carga_2026-12-24_1700_dados_1.csv"
            tempos.write_text("etapa,segundos\ncarga socio,1.50\ntotal,229.10\n", encoding="utf-8")
            self.assertEqual(medir_tcc.total_da_medicao(tempos), 229.1)
            indice = medir_tcc.Indice(pasta / "construcao_2026-12-24_1700_dados_1")
            from datetime import datetime
            indice.anotar("postgresql", "quente", 0, datetime(2026, 12, 24, 17, 0, 5), tempos, 7000.4)
            linhas = indice.caminho.read_text(encoding="utf-8").splitlines()
            self.assertEqual(linhas[0], ",".join(medir_tcc.Indice.CAMPOS))
            self.assertEqual(linhas[1], "postgresql,quente,0,17:00:05,229.10,7000," + tempos.name)

    def test_execucoes_invalidas(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(medir_tcc.main(["--execucoes", "0"]), 1)


class TestEdicaoRapida(unittest.TestCase):
    def test_entra_e_sai_sem_erro(self):
        with sessao.EdicaoRapidaDesligada():
            pass


class PsqlFalso:
    """Faz o papel do Psql: guarda a ordenação do banco e anota os comandos recebidos."""

    def __init__(self, ordenacao):
        self.ordenacao, self.comandos = ordenacao, []

    def ordenacao_do_banco(self, banco):
        return self.ordenacao

    def sql(self, banco, comandos, *opcoes):
        self.comandos.append(comandos)
        if comandos.startswith("DROP DATABASE"):
            self.ordenacao = None
        elif comandos.startswith("CREATE DATABASE"):
            self.ordenacao = "C" if "LC_COLLATE 'C'" in comandos else "Portuguese_Brazil.1252"
        return ""


class TestOrdenacaoDoBanco(unittest.TestCase):
    def test_comando_de_criacao(self):
        self.assertEqual(banco_postgresql.comando_criar_banco("tcc_cnpj"),
                         "CREATE DATABASE tcc_cnpj ENCODING 'UTF8' LC_COLLATE 'C' TEMPLATE template0;")
        with self.assertRaises(ErroTCC):
            banco_postgresql.comando_criar_banco("tcc; DROP")

    def test_banco_novo_e_criado_com_a_ordenacao_c(self):
        psql = PsqlFalso(None)
        self.assertIn("criado", banco_postgresql.preparar_banco(psql, "tcc_cnpj"))
        self.assertEqual(len(psql.comandos), 1)
        self.assertTrue(psql.comandos[0].startswith("CREATE DATABASE tcc_cnpj"))

    def test_banco_com_outra_ordenacao_e_recriado(self):
        psql = PsqlFalso("Portuguese_Brazil.1252")
        self.assertIn("recriado", banco_postgresql.preparar_banco(psql, "tcc_cnpj"))
        self.assertEqual(psql.comandos[0], "DROP DATABASE tcc_cnpj;")
        self.assertTrue(psql.comandos[1].startswith("CREATE DATABASE tcc_cnpj"))
        self.assertEqual(psql.ordenacao, "C")

    def test_banco_com_a_ordenacao_c_fica_como_esta(self):
        psql = PsqlFalso("C")
        banco_postgresql.preparar_banco(psql, "tcc_cnpj")
        self.assertEqual(psql.comandos, [])


if __name__ == "__main__":
    unittest.main()
