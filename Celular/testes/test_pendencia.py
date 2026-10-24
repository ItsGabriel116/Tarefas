"""Resgate pendente sincronizado entre aparelhos e aviso de versões diferentes (arquivo igual no PC e no celular)."""
import copy
import os
import tempfile
import unittest
from datetime import date, timedelta

import dados
import sync


class PendenciaEntreAparelhosTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.a = dados.Dados(os.path.join(self.tmp.name, "a.json"))
        self.a.adicionar_tarefa("Ler", "outra", "facil")
        self.b = dados.Dados(os.path.join(self.tmp.name, "b.json"))
        self.b.d = sync.novo_aparelho_a_partir_de(self.a.d)

    def tearDown(self):
        self.tmp.cleanup()

    def tid(self):
        return self.a.d["tarefas"][0]["id"]

    def tarefa(self, modelo):
        return modelo.d["tarefas"][0]

    def trocar(self):
        """Uma rodada de sincronização completa (como o celular e o PC fazem)."""
        a, b = sync.mesclar(self.a.d, self.b.d), sync.mesclar(self.b.d, self.a.d)
        self.a.d, self.b.d = a, b
        dados.reconstruir(self.a.d)
        dados.reconstruir(self.b.d)

    def test_marcar_num_aparelho_aparece_pendente_no_outro(self):
        self.a.alternar_tarefa(self.tid())
        self.trocar()
        t = self.tarefa(self.b)
        self.assertTrue(t["resgate_pendente"])
        self.assertEqual(t["resgate_pendente_em"], date.today().isoformat())
        self.assertEqual(self.b.pontos, 0)

    def test_desmarcar_no_outro_aparelho_tira_a_pendencia_dos_dois(self):
        self.a.alternar_tarefa(self.tid())
        self.trocar()
        ok, _ = self.b.alternar_tarefa(self.tid())  # desmarca no B
        self.assertTrue(ok)
        self.trocar()
        for m in (self.a, self.b):
            self.assertFalse(self.tarefa(m).get("resgate_pendente"))
            self.assertNotIn("resgate_pendente_em", self.tarefa(m))

    def test_resgatar_num_aparelho_conclui_nos_dois_e_paga_uma_vez(self):
        self.a.alternar_tarefa(self.tid())
        self.trocar()
        ok, _ = self.b.resgatar_tarefa(self.tid())
        self.assertTrue(ok)
        self.trocar()
        for m in (self.a, self.b):
            self.assertTrue(self.tarefa(m)["concluida"])
            self.assertFalse(self.tarefa(m).get("resgate_pendente"))
            self.assertEqual(m.pontos, 10)

    def test_resgate_nos_dois_ao_mesmo_tempo_conta_uma_vez(self):
        self.a.alternar_tarefa(self.tid())
        self.trocar()
        self.a.resgatar_tarefa(self.tid())
        self.b.resgatar_tarefa(self.tid())  # antes de sincronizar
        self.trocar()
        self.assertEqual(self.a.pontos, 10)
        self.assertEqual(self.b.pontos, 10)

    def test_pendencia_marcada_depois_de_o_outro_resgatar_nao_sobrevive_concluida(self):
        self.a.alternar_tarefa(self.tid())
        self.trocar()
        self.a.resgatar_tarefa(self.tid())
        # o B (sem saber) desmarca e marca de novo: a marca dele é mais nova que a do resgate
        self.b.alternar_tarefa(self.tid())
        self.b.alternar_tarefa(self.tid())
        self.trocar()
        for m in (self.a, self.b):
            self.assertTrue(self.tarefa(m)["concluida"])
            self.assertFalse(self.tarefa(m).get("resgate_pendente"))  # concluída não fica "aguardando"
            self.assertEqual(m.pontos, 10)

    def test_resgate_automatico_dos_dois_aparelhos_vira_um_evento_so(self):
        ontem = (date.today() - timedelta(days=1)).isoformat()
        t = self.tarefa(self.a)
        t["resgate_pendente"], t["resgate_pendente_em"] = True, ontem
        self.a._tocar(t)
        self.trocar()
        self.assertTrue(self.tarefa(self.b)["resgate_pendente"])
        self.a.verificar_resets()
        self.b.verificar_resets()  # os dois resgatam sozinhos, cada um no seu relógio
        self.trocar()
        automaticos = [e for e in self.a.d["eventos"] if e.get("resgate_automatico")]
        self.assertEqual(len(automaticos), 1)
        self.assertEqual(automaticos[0]["id"], f"auto-{self.tid()}-{ontem}")
        self.assertEqual(self.a.pontos, 10)
        self.assertEqual(self.b.pontos, 10)

    def test_aparelho_novo_recebe_a_pendencia(self):
        self.a.alternar_tarefa(self.tid())
        novo = sync.novo_aparelho_a_partir_de(self.a.d)
        self.assertTrue(novo["tarefas"][0]["resgate_pendente"])

    def test_tarefa_nova_vinda_do_outro_aparelho_chega_pendente(self):
        vazio = dados.Dados(os.path.join(self.tmp.name, "c.json"))
        vazio.adicionar_tarefa("Outra", "outra", "facil")
        self.a.alternar_tarefa(self.tid())
        r = sync.mesclar(vazio.d, self.a.d)
        ler = next(t for t in r["tarefas"] if t["nome"] == "Ler")
        self.assertTrue(ler["resgate_pendente"])


class AvisoDeVersaoTests(unittest.TestCase):
    def test_versoes_iguais_nao_avisam(self):
        self.assertEqual(dados.texto_versao_remota(dados.PROTOCOLO, "1.2.3", "PC"), "")

    def test_outro_aparelho_sem_protocolo_e_versao_antiga(self):
        texto = dados.texto_versao_remota(None, "", "celular")
        self.assertIn("versão antiga", texto)
        self.assertIn("celular", texto)

    def test_outro_aparelho_mais_novo_pede_para_atualizar_este(self):
        texto = dados.texto_versao_remota(dados.PROTOCOLO + 1, "9.9.9", "PC")
        self.assertIn("mais nova", texto)
        self.assertIn("(9.9.9)", texto)
        self.assertIn("atualize este aparelho", texto)

    def test_valor_estranho_conta_como_antigo(self):
        for estranho in ("2", 2.0, True, [], {}):
            self.assertIn("antiga", dados.texto_versao_remota(estranho, "", "PC"), repr(estranho))


if __name__ == "__main__":
    unittest.main()
