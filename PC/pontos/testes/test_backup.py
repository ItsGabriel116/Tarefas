"""Cópias de segurança e restauração (arquivo igual no PC e no celular)."""
import json
import os
import tempfile
import unittest
from datetime import date

import backups
import dados


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "dados.json")
        self.m = dados.Dados(self.caminho)

    def tearDown(self):
        self.tmp.cleanup()

    def concluir(self, nome):
        self.m.adicionar_tarefa(nome, "outra", "facil")
        t = next(x for x in self.m.d["tarefas"] if x["nome"] == nome)
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        return t["id"]

    def arquivos(self, prefixo=""):
        return sorted(n for n in os.listdir(self.tmp.name)
                      if n.startswith(prefixo) and n.endswith((".json", ".json.gz")))

    # ---------- criar ----------
    def test_backup_diario_e_completo_e_so_um_por_dia(self):
        self.concluir("A")
        destino = self.m.backup_diario()
        self.assertEqual(os.path.basename(destino), f"dados.backup-{date.today().isoformat()}.json.gz")
        d = backups.abrir_json(destino)  # compactada
        self.assertEqual(len(d["eventos"]), len(self.m.d["eventos"]))  # com o histórico dentro
        self.assertIsNone(self.m.backup_diario())  # segunda chamada no mesmo dia não faz nada
        self.assertEqual(len(self.arquivos("dados.backup-")), 1)

    def test_diarias_e_de_antes_de_sincronizar_dividem_o_limite(self):
        for dia in range(1, 8):
            for prefixo in ("dados.backup-", "dados.antes-da-sinc-"):
                open(os.path.join(self.tmp.name, f"{prefixo}2000-01-0{dia}.json.gz"), "wb").close()
        manual = os.path.join(self.tmp.name, "dados.backup-manual-20000101-000000.json.gz")
        open(manual, "wb").close()
        self.m._podar_copias("dados.backup-")
        nomes = [n for n in os.listdir(self.tmp.name) if n.startswith(("dados.backup-2", "dados.antes-da-sinc-"))]
        self.assertEqual(len(nomes), 5)
        self.assertTrue(all(n[-18:-8] >= "2000-01-05" for n in nomes), nomes)
        self.assertTrue(os.path.exists(manual))

    def test_backup_diario_mantem_so_os_mais_recentes(self):
        for dia in range(1, 9):
            open(os.path.join(self.tmp.name, f"dados.backup-2026-01-0{dia}.json"), "w").close()
        self.m.backup_diario()
        nomes = self.arquivos("dados.backup-")
        self.assertEqual(len(nomes), backups_manter("dados.backup-"))
        self.assertIn(f"dados.backup-{date.today().isoformat()}.json.gz", nomes)
        self.assertNotIn("dados.backup-2026-01-01.json", nomes)

    def test_copia_antes_de_mesclar_e_completa(self):
        self.concluir("A")
        destino = self.m.copia_antes_de_mesclar()
        self.assertEqual(len(backups.abrir_json(destino)["eventos"]), 1)

    def test_backup_manual_nao_conta_como_diario(self):
        manual = self.m.backup_manual()
        self.assertEqual(backups.tipo_do_arquivo(os.path.basename(manual)), "Cópia manual")
        self.m.backup_diario()
        self.assertEqual(len(self.arquivos("dados.backup-manual-")), 1)

    # ---------- listar ----------
    def test_lista_so_as_copias_conhecidas_com_o_tipo(self):
        self.m.backup_diario()
        self.m.copia_antes_de_mesclar()
        open(os.path.join(self.tmp.name, "dados.json.corrompido"), "w").close()
        open(os.path.join(self.tmp.name, "qualquer-coisa.json"), "w").close()
        tipos = sorted(i["tipo"] for i in self.m.listar_backups())
        self.assertEqual(tipos, ["Antes de sincronizar", "Arquivo ilegível guardado", "Cópia diária"])

    # ---------- restaurar ----------
    def test_restaurar_volta_ao_estado_da_copia_e_guarda_o_atual(self):
        self.concluir("A")
        copia = self.m.backup_manual()
        pontos_na_copia = self.m.pontos
        self.concluir("B")
        self.assertGreater(self.m.pontos, pontos_na_copia)
        ok, msg = self.m.restaurar_backup(copia)
        self.assertTrue(ok, msg)
        self.assertEqual(self.m.pontos, pontos_na_copia)
        self.assertEqual([t["nome"] for t in self.m.d["tarefas"]], ["A"])
        self.assertEqual(len(self.arquivos("dados.antes-de-restaurar-")), 1)  # dá para desfazer a restauração
        novo = dados.Dados(self.caminho)  # e o que foi gravado em disco confere
        self.assertEqual(novo.pontos, pontos_na_copia)
        self.assertEqual([t["nome"] for t in novo.d["tarefas"]], ["A"])

    def test_desfazer_a_restauracao_usando_a_copia_de_antes(self):
        self.concluir("A")
        copia = self.m.backup_manual()
        self.concluir("B")
        pontos_total = self.m.pontos
        self.m.restaurar_backup(copia)
        antes = os.path.join(self.tmp.name, self.arquivos("dados.antes-de-restaurar-")[0])
        ok, _ = self.m.restaurar_backup(antes)
        self.assertTrue(ok)
        self.assertEqual(self.m.pontos, pontos_total)
        self.assertEqual(dados.Dados(self.caminho).pontos, pontos_total)

    def test_restaurar_mantem_preferencias_e_identidade_deste_aparelho(self):
        copia = self.m.backup_manual()
        self.m.definir_tema(modo="light")
        id_antes = self.m.d["dispositivo_id"]
        d = backups.abrir_json(copia)
        d["config"]["tema"]["modo"] = "dark"
        d["dispositivo_id"] = "outro-aparelho"
        with open(copia, "w", encoding="utf-8") as f:
            json.dump(d, f)
        ok, _ = self.m.restaurar_backup(copia)
        self.assertTrue(ok)
        self.assertEqual(self.m.d["config"]["tema"]["modo"], "light")
        self.assertEqual(self.m.d["dispositivo_id"], id_antes)

    def test_copias_compactadas_sao_bem_menores_e_as_antigas_continuam_valendo(self):
        for i in range(30):
            self.concluir(f"Tarefa {i}")
        nova = self.m.backup_manual()
        self.assertTrue(nova.endswith(".json.gz"))
        antiga = os.path.join(self.tmp.name, "dados.backup-manual-20200101-000000.json")
        with open(antiga, "w", encoding="utf-8") as f:
            json.dump(self.m.d, f)
        self.assertLess(os.path.getsize(nova) * 3, os.path.getsize(antiga))
        self.assertEqual(sorted(i["nome"] for i in self.m.listar_backups() if i["tipo"] == "Cópia manual"),
                         [os.path.basename(antiga), os.path.basename(nova)])
        self.assertTrue(self.m.restaurar_backup(antiga)[0])
        self.assertTrue(self.m.restaurar_backup(nova)[0])
        cortada = os.path.join(self.tmp.name, "dados.backup-manual-20200102-000000.json.gz")
        with open(nova, "rb") as f, open(cortada, "wb") as g:
            g.write(f.read()[:200])
        self.assertFalse(self.m.restaurar_backup(cortada)[0])

    def test_um_por_dia_tambem_com_a_copia_antiga_sem_compactar(self):
        hoje = os.path.join(self.tmp.name, f"dados.backup-{date.today().isoformat()}.json")
        with open(hoje, "w", encoding="utf-8") as f:
            json.dump(self.m.d, f)
        self.m.backup_diario()
        self.assertEqual(self.arquivos("dados.backup-"), [os.path.basename(hoje)])

    def test_restaurar_recusa_arquivo_ruim_sem_mexer_nos_dados(self):
        self.concluir("A")
        pontos = self.m.pontos
        ruim = os.path.join(self.tmp.name, "dados.json.corrompido")
        with open(ruim, "w") as f:
            f.write("{nao e json")
        ok, msg = self.m.restaurar_backup(ruim)
        self.assertFalse(ok)
        self.assertIn("Não consegui ler", msg)
        self.assertEqual(self.m.pontos, pontos)
        self.assertEqual(self.arquivos("dados.antes-de-restaurar-"), [])  # nem criou cópia à toa

    def test_restaurar_recusa_copia_antiga_so_com_o_estado(self):
        parcial = os.path.join(self.tmp.name, "dados.json.antes-da-sinc-wifi.json")
        d = json.loads(json.dumps(self.m.d))
        d["eventos"], d["eventos_arquivo"] = [], "dados.eventos.jsonl"
        with open(parcial, "w") as f:
            json.dump(d, f)
        ok, msg = self.m.restaurar_backup(parcial)
        self.assertFalse(ok)
        self.assertIn("sem o histórico", msg)

    def test_restaurar_recusa_formato_antigo_e_arquivo_alheio(self):
        for conteudo, trecho in (({"versao_dados": 1, "tarefas": [], "recompensas": [], "eventos": []}, "versão antiga"),
                                 ({"qualquer": 1}, "não parece")):
            arq = os.path.join(self.tmp.name, "dados.backup-x.json")
            with open(arq, "w") as f:
                json.dump(conteudo, f)
            ok, msg = self.m.restaurar_backup(arq)
            self.assertFalse(ok)
            self.assertIn(trecho, msg)


def backups_manter(prefixo):
    import dados_backup
    return dados_backup.MANTER_AUTOMATICAS if prefixo in dados_backup.AUTOMATICAS else dados_backup.MANTER[prefixo]


if __name__ == "__main__":
    unittest.main()
