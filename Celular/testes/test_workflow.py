"""O workflow do APK (.github/workflows/gerar-apk.yml) e o pyproject.toml usam a mesma versão do Flet."""
import os
import re
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORKFLOW = os.path.join(RAIZ, ".github", "workflows", "gerar-apk.yml")


def _ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(os.path.exists(WORKFLOW), "workflow não encontrado (pasta Celular copiada sozinha)")
class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.wf = _ler(WORKFLOW)

    def test_versao_do_flet_igual_nos_tres_lugares(self):
        release = re.search(r'^\s*FLET_RELEASE:\s*"([^"]+)"', self.wf, re.M).group(1)
        padrao = re.search(r'flet_versao:\s*\n(?:\s+\w+:.*\n)*?\s+default:\s*"([^"]+)"', self.wf).group(1)
        pyproject = re.search(r'"flet==([^"]+)"', _ler(os.path.join(RAIZ, "Celular", "pyproject.toml"))).group(1)
        self.assertEqual({release, padrao, pyproject}, {release},
                         f"FLET_RELEASE={release}, default do input={padrao}, pyproject={pyproject}")

    def test_versao_do_flet_nao_fica_escrita_nos_jobs(self):
        corpo = self.wf.split("jobs:", 1)[1]
        self.assertNotRegex(corpo, r"'\d+\.\d+\.\d+'|== \"\d+\.\d+\.\d+\"")

    def test_restore_keys_usa_cache_v(self):
        self.assertIn("-v${{ env.CACHE_V }}-", self.wf)
        self.assertNotRegex(self.wf, r"-v1-\s*$")
