"""Testes do histórico de eventos em arquivo próprio (dados.eventos.jsonl)."""
import json
import os
import shutil
import tempfile
import unittest

import dados


def _pontos_apos_reabrir(caminho):
    return dados.Dados(caminho)


class EventosSeparadosTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = self.tmp.name
        self.caminho = os.path.join(self.pasta, "dados.json")
        self.eventos = os.path.join(self.pasta, "dados.eventos.jsonl")
        self.modelo = dados.Dados(self.caminho)

    def tearDown(self):
        self.tmp.cleanup()

    def _concluir(self, modelo, nome):
        modelo.adicionar_tarefa(nome, "outra", "facil")
        tarefa = next(t for t in modelo.d["tarefas"] if t["nome"] == nome)
        ok, _ = modelo.alternar_tarefa(tarefa["id"])
        self.assertTrue(ok)
        ok, _ = modelo.resgatar_tarefa(tarefa["id"])
        self.assertTrue(ok)
        return tarefa["id"]

    def _linhas(self):
        with open(self.eventos, "r", encoding="utf-8") as f:
            return [ln for ln in f.read().split("\n") if ln.strip()]

    def test_sem_nenhum_evento_o_arquivo_existe_e_nao_ha_falso_alarme(self):
        self.modelo.adicionar_tarefa("So criei, nao concluí", "outra", "facil")
        self.assertTrue(os.path.exists(self.eventos))
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertIsNone(novo.aviso_recuperacao)
        self.assertEqual([t["nome"] for t in novo.d["tarefas"]], ["So criei, nao concluí"])

    def test_dados_json_nao_leva_os_eventos(self):
        self._concluir(self.modelo, "A")
        with open(self.caminho, "r", encoding="utf-8") as f:
            estado = json.load(f)
        self.assertEqual(estado["eventos"], [])
        self.assertEqual(estado["eventos_arquivo"], "dados.eventos.jsonl")
        self.assertEqual(len(self._linhas()), len(self.modelo.d["eventos"]))

    def test_cada_acao_so_acrescenta_linhas(self):
        self._concluir(self.modelo, "A")
        antes = self._linhas()
        tamanho = os.path.getsize(self.eventos)
        self._concluir(self.modelo, "B")
        depois = self._linhas()
        self.assertEqual(depois[:len(antes)], antes)  # o que já estava gravado não foi tocado
        self.assertGreater(len(depois), len(antes))
        self.assertGreater(os.path.getsize(self.eventos), tamanho)

    def test_saldo_e_tarefas_voltam_iguais_ao_reabrir(self):
        id_a = self._concluir(self.modelo, "A")
        self._concluir(self.modelo, "B")
        self.modelo.alternar_tarefa(id_a)  # desfaz A
        pontos = self.modelo.pontos
        concluidas = {t["nome"]: t["concluida"] for t in self.modelo.d["tarefas"]}
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, pontos)
        self.assertEqual({t["nome"]: t["concluida"] for t in novo.d["tarefas"]}, concluidas)
        self.assertEqual(len(novo.d["eventos"]), len(self.modelo.d["eventos"]))

    def test_converte_arquivo_antigo_com_eventos_dentro(self):
        self._concluir(self.modelo, "A")
        self._concluir(self.modelo, "B")
        pontos, n = self.modelo.pontos, len(self.modelo.d["eventos"])
        # simula o dados.json da versão anterior: eventos dentro, sem arquivo de eventos
        antigo = dict(self.modelo.d)
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(antigo, f, ensure_ascii=False, indent=2)
        os.remove(self.eventos)
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, pontos)
        self.assertEqual(len(novo.d["eventos"]), n)
        self.assertTrue(os.path.exists(self.eventos))
        self.assertEqual(len(self._linhas()), n)
        backup = os.path.join(self.pasta, "dados.antes-do-historico-separado.json")
        self.assertTrue(os.path.exists(backup))
        with open(backup, "r", encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["eventos"]), n)
        with open(self.caminho, "r", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["eventos"], [])
        self.assertIsNone(novo.aviso_recuperacao)

    def test_ultima_linha_cortada_e_descartada_sem_aviso(self):
        self._concluir(self.modelo, "A")
        n = len(self.modelo.d["eventos"])
        with open(self.eventos, "a", encoding="utf-8") as f:
            f.write('{"id":"x","ts":"2026-01-01T10:00:00.000","tipo":"conc')  # queda no meio da gravação
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(len(novo.d["eventos"]), n)
        self.assertIsNone(novo.aviso_recuperacao)
        self._concluir(novo, "B")  # o próximo salvamento limpa a linha cortada
        for linha in self._linhas():
            json.loads(linha)
        self.assertEqual(len(self._linhas()), len(novo.d["eventos"]))

    def test_linha_ruim_no_meio_gera_aviso_e_nao_perde_o_resto(self):
        self._concluir(self.modelo, "A")
        self._concluir(self.modelo, "B")
        linhas = self._linhas()
        n = len(linhas)
        linhas.insert(1, "isto não é json")
        with open(self.eventos, "w", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n")
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(len(novo.d["eventos"]), n)
        self.assertIn("ilegíve", novo.aviso_recuperacao)

    def test_arquivo_de_eventos_sumido_recupera_do_backup_completo(self):
        self._concluir(self.modelo, "A")
        pontos = self.modelo.pontos
        # backup completo (como o criado na conversão), depois o arquivo de eventos some
        completo = dict(self.modelo.d)
        with open(os.path.join(self.pasta, "dados.antes-da-v5.json"), "w", encoding="utf-8") as f:
            json.dump(completo, f, ensure_ascii=False)
        os.remove(self.eventos)
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, pontos)
        self.assertIn("recuperado", novo.aviso_recuperacao)
        self.assertTrue(os.path.exists(self.eventos))

    def test_arquivo_de_eventos_sumido_sem_backup_avisa(self):
        self._concluir(self.modelo, "A")
        os.remove(self.eventos)
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, 0)
        self.assertIn("não foi encontrado", novo.aviso_recuperacao)

    def test_dados_json_corrompido_recupera_estado_do_backup_e_eventos_do_arquivo(self):
        self._concluir(self.modelo, "A")
        pontos = self.modelo.pontos
        # backup só do estado (como a cópia feita antes de cada sincronização)
        shutil.copyfile(self.caminho, self.caminho + ".antes-da-sinc-wifi.json")
        with open(self.caminho, "w", encoding="utf-8") as f:
            f.write("{ quebrado")
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, pontos)
        self.assertEqual([t["nome"] for t in novo.d["tarefas"]], ["A"])
        self.assertIn("recuperados", novo.aviso_recuperacao)

    def test_eventos_que_sumiram_da_memoria_reescrevem_o_arquivo(self):
        self._concluir(self.modelo, "A")
        self._concluir(self.modelo, "B")
        self.modelo.d["eventos"] = self.modelo.d["eventos"][:1]  # ex.: dados adotados de outro aparelho
        self.modelo.salvar()
        self.assertEqual(len(self._linhas()), 1)
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(len(novo.d["eventos"]), 1)

    def test_eventos_vindos_da_mesclagem_sao_acrescentados(self):
        self._concluir(self.modelo, "A")
        outro_dir = tempfile.TemporaryDirectory()
        try:
            outro = dados.Dados(os.path.join(outro_dir.name, "dados.json"))
            outro.d = json.loads(json.dumps(self.modelo.d))  # mesmo ponto de partida
            outro.d["dispositivo_id"] = "celular"
            self._concluir(outro, "C")
            import sync
            self.modelo.d = sync.mesclar(self.modelo.d, outro.d)
            self.modelo.salvar()
        finally:
            outro_dir.cleanup()
        self.assertEqual(len(self._linhas()), len(self.modelo.d["eventos"]))
        novo = _pontos_apos_reabrir(self.caminho)
        self.assertEqual(novo.pontos, self.modelo.pontos)


if __name__ == "__main__":
    unittest.main()
