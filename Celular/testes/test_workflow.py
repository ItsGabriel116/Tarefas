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

    def test_plugin_de_notificacoes_igual_no_workflow_e_no_pyproject(self):
        achar = r'"flet-android-notifications==([^"]+)"'
        pyproject = re.search(achar, _ler(os.path.join(RAIZ, "Celular", "pyproject.toml"))).group(1)
        self.assertEqual(re.findall(achar, self.wf), [pyproject])
        self.assertIn("flet-android-notifications-patch --project-root build/flutter", self.wf)
        self.assertIn("--android-legacy-packaging", self.wf)  # APK de ~29 MB

    def test_versao_do_flet_nao_fica_escrita_nos_jobs(self):
        corpo = self.wf.split("jobs:", 1)[1]
        self.assertNotRegex(corpo, r"'\d+\.\d+\.\d+'|== \"\d+\.\d+\.\d+\"")

    def test_env_de_job_nao_le_o_env_do_workflow(self):
        """No "env:" de um job o GitHub só aceita github/inputs/vars/needs/secrets/matrix/strategy: usar ${{ env.X }}
        ali invalida o arquivo inteiro (a execução falha em 0 s com "workflow file issue")."""
        problemas = []
        linhas = self.wf.split("jobs:", 1)[1].splitlines()
        dentro = False
        for n, linha in enumerate(linhas):
            if re.match(r"^    env:\s*$", linha):  # env do job (4 espaços); o dos passos tem mais recuo
                dentro = True
                continue
            if dentro:
                if linha.strip() and not linha.startswith("      "):
                    dentro = False
                elif re.search(r"\$\{\{[^}]*\benv\.", linha):
                    problemas.append(linha.strip())
        self.assertEqual(problemas, [])

    def test_versao_do_flet_resolvida_antes_de_usar(self):
        self.assertEqual(self.wf.count('FLET_VERSAO=${FLET_ENTRADA:-$FLET_RELEASE}'), 3)  # fumaça, prints e apk

    def test_restore_keys_usa_cache_v(self):
        self.assertIn("-v${{ env.CACHE_V }}-", self.wf)
        self.assertNotRegex(self.wf, r"-v1-\s*$")


PC_WORKFLOW = os.path.join(RAIZ, ".github", "workflows", "testes-pc.yml")


@unittest.skipUnless(os.path.exists(WORKFLOW) and os.path.exists(PC_WORKFLOW), "workflows não encontrados")
class ArtefatosTests(unittest.TestCase):
    """Artefatos contam na cota de armazenamento do Actions (500 MB no plano gratuito). Quando ela acaba, o upload
    falha e, se o Release dependesse dele, nada seria publicado. Por isso o Release sai direto do job que compila."""

    def setUp(self):
        self.workflows = {"gerar-apk.yml": _ler(WORKFLOW), "testes-pc.yml": _ler(PC_WORKFLOW)}

    def test_release_nao_depende_de_artefato(self):
        for nome, texto in self.workflows.items():
            self.assertNotIn("download-artifact", texto, nome)

    def test_todo_upload_de_artefato_e_curto_e_nao_derruba_o_build(self):
        for nome, texto in self.workflows.items():
            passos = re.split(r"\n(?=      - name: )", texto)
            enviam = [p for p in passos if "upload-artifact" in p]
            self.assertTrue(enviam, nome)
            for passo in enviam:
                self.assertIn("continue-on-error: true", passo, nome)
                self.assertRegex(passo, r"retention-days: 1\b", nome)

    def test_so_o_job_que_compila_tem_escrita_e_nao_guarda_o_token(self):
        for nome, texto in self.workflows.items():
            self.assertEqual(len(re.findall(r"contents: write", texto)), 1, nome)
            self.assertIn("persist-credentials: false", texto, nome)

    def test_release_so_vira_publico_depois_do_envio_completo(self):
        for nome, texto in self.workflows.items():
            self.assertIn("--draft", texto, nome)
            self.assertIn("--draft=false", texto, nome)


@unittest.skipUnless(os.path.exists(WORKFLOW), "workflow não encontrado (pasta Celular copiada sozinha)")
class FiltroDePastasTests(unittest.TestCase):
    """O filtro de pastas do push e o do pull_request são listas escritas duas vezes e precisam cobrir o núcleo
    compartilhado (o que está em atualizar_nucleo.py). Se esquecer um arquivo, mudar só ele não gera o APK."""

    @staticmethod
    def _paths(texto, evento):
        bloco = re.search(rf"^  {evento}:\s*\n((?:(?:    .*|\s*)\n)+?)(?=^  \S|^\S|\Z)", texto, re.M)
        achado = re.search(r"^    paths:\s*\n((?:      - .*\n|\s*#.*\n)+)", bloco.group(1), re.M)
        return re.findall(r'^      - "([^"]+)"', achado.group(1), re.M)

    def setUp(self):
        self.wf = _ler(WORKFLOW)

    def test_push_e_pull_request_usam_a_mesma_lista(self):
        self.assertEqual(self._paths(self.wf, "push"), self._paths(self.wf, "pull_request"))

    def test_a_lista_cobre_o_nucleo_compartilhado(self):
        import importlib.util
        caminho = os.path.join(RAIZ, "PC", "pontos", "atualizar_nucleo.py")
        if not os.path.exists(caminho):
            self.skipTest("PC/pontos/atualizar_nucleo.py não encontrado")
        spec = importlib.util.spec_from_file_location("atualizar_nucleo_pc", caminho)
        nucleo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nucleo)
        esperados = {f"PC/pontos/{n}" for n in nucleo.NUCLEO}
        esperados |= {f"PC/pontos/testes/{n}" for n in nucleo.TESTES_COMPARTILHADOS}
        esperados.add("PC/pontos/atualizar_nucleo.py")
        for evento in ("push", "pull_request"):
            faltando = esperados - set(self._paths(self.wf, evento))
            self.assertEqual(faltando, set(), f"gerar-apk.yml ({evento}) não filtra: {sorted(faltando)}")


@unittest.skipUnless(os.path.exists(WORKFLOW) and os.path.exists(PC_WORKFLOW), "workflows não encontrados")
class GastoDeMinutosTests(unittest.TestCase):
    """O Actions cobra por minuto (o Windows em dobro). Estas regras mantêm o gasto baixo: se alguém desfizer uma,
    o teste lembra por quê."""

    def setUp(self):
        self.apk, self.pc = _ler(WORKFLOW), _ler(PC_WORKFLOW)

    def test_concurrency_usa_o_nome_da_branch(self):
        """Com github.ref, o pedido de mudança (refs/pull/N/merge) e a execução manual (refs/heads/x) da mesma branch
        eram grupos diferentes e rodavam os dois ao mesmo tempo."""
        grupos = re.findall(r"^\s*group:\s*(.+)$", self.apk + self.pc, re.M)
        self.assertEqual(len(grupos), 3, grupos)
        for g in grupos:
            self.assertIn("github.head_ref || github.ref_name", g)
            self.assertNotIn("github.ref }}", g)

    def test_prints_so_na_execucao_manual(self):
        self.assertRegex(self.apk, r"  prints:\n(?:    #.*\n)*    if: github\.event_name == 'workflow_dispatch'")

    def test_testes_do_pc_no_pedido_de_mudanca_rodam_no_linux(self):
        job = self.pc.split("\n  testes-pc:\n", 1)[1].split("\n  exe:\n", 1)[0]
        self.assertIn("github.event_name == 'pull_request' && 'ubuntu-latest' || 'windows-latest'", job)
        self.assertIn("xvfb-run", job)
        self.assertIn("PYSTRAY_BACKEND: dummy", job)
        # o executável continua no Windows
        self.assertRegex(self.pc.split("\n  exe:\n", 1)[1], r"    runs-on: windows-latest\n")

    def test_exe_so_e_gerado_com_versao_nova_ou_na_execucao_manual(self):
        """Sem versão nova o .exe não seria publicado e custa ~4 min cobrados no Windows. A execução manual gera
        sempre (é o teste do executável) e, na dúvida ao consultar o GitHub, o passo diz \"sim\"."""
        exe = self.pc.split("\n  exe:\n", 1)[1]
        cond = re.search(r"^    if: (.+)$", exe, re.M).group(1)
        self.assertIn("github.event_name == 'workflow_dispatch'", cond)
        self.assertIn("needs.testes-pc.outputs.nova == 'sim'", cond)
        self.assertIn("github.event_name != 'pull_request'", cond)
        job = self.pc.split("\n  testes-pc:\n", 1)[1].split("\n  exe:\n", 1)[0]
        self.assertIn("nova: ${{ steps.release.outputs.nova }}", job)
        self.assertIn("releases/tags/pc-v$VERSAO", job)
        self.assertRegex(job, r"if gh api .*; then NOVA=nao; else NOVA=sim; fi")  # erro na consulta = gerar
