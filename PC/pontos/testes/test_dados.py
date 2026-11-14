"""Testes de regressão sem dependência da interface gráfica."""
import copy
import os
import tempfile
import unittest

import dados
import sync


class DadosRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "dados.json")
        self.modelo = dados.Dados(self.caminho)

    def tearDown(self):
        self.tmp.cleanup()

    def test_tarefa_concluida_pontua_e_entra_no_historico(self):
        self.modelo.adicionar_tarefa("Ler 10 páginas", "outra", "facil")
        tarefa = self.modelo.d["tarefas"][0]
        ok, _ = self.modelo.alternar_tarefa(tarefa["id"])
        self.assertTrue(ok)
        self.assertEqual(self.modelo.pontos, 0)  # marcar só deixa o resgate pendente
        ok, _ = self.modelo.resgatar_tarefa(tarefa["id"])
        self.assertTrue(ok)
        self.assertEqual(self.modelo.pontos, 10)
        historico = self.modelo.historico_exibicao()
        self.assertTrue(any(item["tipo"] == "concluir" for item in historico))

    def test_cache_historico_invalida_apos_gravacao(self):
        primeiro = self.modelo.historico_exibicao()
        self.assertIs(primeiro, self.modelo.historico_exibicao())
        self.modelo.adicionar_tarefa("Tarefa", "outra", "facil")
        tarefa = self.modelo.d["tarefas"][0]
        self.modelo.alternar_tarefa(tarefa["id"])
        self.modelo.resgatar_tarefa(tarefa["id"])
        atualizado = self.modelo.historico_exibicao()
        self.assertIsNot(primeiro, atualizado)
        self.assertTrue(atualizado)
        self.assertIs(atualizado, self.modelo.historico_exibicao())

    def test_historico_exibicao_tem_chave_estavel_para_reaproveitar_linha(self):
        self.modelo.adicionar_tarefa("Tarefa com ID", "outra", "facil")
        tarefa = self.modelo.d["tarefas"][0]
        self.modelo.alternar_tarefa(tarefa["id"])
        self.modelo.resgatar_tarefa(tarefa["id"])
        primeiro = self.modelo.historico_exibicao()
        evento = next(item for item in primeiro if item["tipo"] == "concluir")
        chave = evento.get("_ui_id")
        self.assertTrue(chave.startswith("evento:"))
        self.assertEqual(chave, next(item for item in self.modelo.historico_exibicao()
                                     if item["tipo"] == "concluir").get("_ui_id"))
        self.assertTrue(all(item.get("_ui_id") for item in primeiro))

    def test_cache_de_recompensas_invalida_apos_nova_recompensa(self):
        primeiro = self.modelo.recompensas_ordenadas()
        self.assertIs(primeiro, self.modelo.recompensas_ordenadas())
        self.modelo.adicionar_recompensa("Livro", 20)
        atualizado = self.modelo.recompensas_ordenadas()
        self.assertEqual(len(atualizado), 1)
        self.assertIsNot(primeiro, atualizado)

    def test_dados_persistem_apos_reabrir(self):
        self.modelo.adicionar_tarefa("Caminhar", "outra", "media")
        esperado = self.modelo.d["tarefas"][0]["id"]
        recarregado = dados.Dados(self.caminho)
        self.assertEqual(recarregado.d["tarefas"][0]["id"], esperado)

    def test_recupera_backup_quando_json_principal_esta_corrompido(self):
        self.modelo.adicionar_tarefa("Dados de recuperação", "outra", "facil")
        backup = self.caminho + ".antes-da-sinc-wifi.json"
        with open(self.caminho, "rb") as origem, open(backup, "wb") as destino:
            destino.write(origem.read())
        with open(self.caminho, "w", encoding="utf-8") as arquivo:
            arquivo.write('{"tarefas": [')

        recuperado = dados.Dados(self.caminho)
        self.assertEqual(recuperado.d["tarefas"][0]["nome"], "Dados de recuperação")
        self.assertTrue(recuperado.aviso_recuperacao)
        self.assertTrue(os.path.isfile(self.caminho + ".corrompido"))

    def test_importar_imagem_mantem_funcionalidade_apos_modularizar(self):
        if dados.Image is None:
            self.skipTest("Pillow não está instalado")
        origem = os.path.join(self.tmp.name, "origem.png")
        dados.Image.new("RGB", (32, 24), (40, 80, 120)).save(origem)
        relativo = self.modelo.importar_imagem(origem)
        self.assertTrue(os.path.isfile(self.modelo.caminho_imagem(relativo)))

    def test_mesclagem_e_idempotente(self):
        local = copy.deepcopy(self.modelo.d)
        remoto = copy.deepcopy(self.modelo.d)
        resultado, mudou = sync.mesclar(local, remoto, retornar_alteracao=True)
        self.assertFalse(mudou)
        self.assertEqual(resultado, local)

    def test_mesclagem_adiciona_tarefa_remota(self):
        remoto = dados.Dados(os.path.join(self.tmp.name, "remoto.json"))
        remoto.adicionar_tarefa("Sincronizada", "outra", "facil")
        resultado, mudou = sync.mesclar(
            copy.deepcopy(self.modelo.d), copy.deepcopy(remoto.d), retornar_alteracao=True
        )
        self.assertTrue(mudou)
        self.assertEqual([t["nome"] for t in resultado["tarefas"]], ["Sincronizada"])

    def test_api_publica_esta_distribuida_em_mixins(self):
        for metodo in (
            "salvar", "adicionar_tarefa", "adicionar_recompensa", "historico_exibicao",
            "info_estatisticas", "definir_tema", "importar_imagem",
        ):
            with self.subTest(metodo=metodo):
                self.assertTrue(callable(getattr(self.modelo, metodo)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
