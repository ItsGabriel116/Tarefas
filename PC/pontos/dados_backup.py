"""Parte da camada de dados: cópias de segurança e restauração.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois).
"""
import backups
from regras import CONFIG_LOCAL, PADRAO, VERSAO_DADOS, _mesclar, copy, date, datetime, json, logging, os, reconstruir

# quantas cópias de cada tipo ficam (as mais antigas são apagadas): prefixo do nome -> quantas
MANTER = {"dados.backup-manual-": 5, "dados.antes-de-restaurar-": 3}
# a cópia do dia e a de antes de sincronizar dividem o mesmo limite: ficam as mais recentes entre as duas
AUTOMATICAS = ("dados.backup-", "dados.antes-da-sinc-")
MANTER_AUTOMATICAS = 5


class BackupMixin:
    def _gravar_copia_completa(self, destino):
        """Grava os dados COMPLETOS (inclusive o histórico) de forma segura: arquivo temporário + troca."""
        tmp = destino + ".tmp"
        try:
            if destino.endswith(".gz"):  # compactada: ~10x menor (as cópias guardam o histórico inteiro)
                with open(tmp, "wb") as f:
                    backups.gravar_json_compactado(f, self.d)
                    f.flush()
                    os.fsync(f.fileno())
            else:
                with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(self.d, ensure_ascii=False, separators=(",", ":")))
                    f.flush()
                    os.fsync(f.fileno())
            os.replace(tmp, destino)
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
        return destino

    def _podar_copias(self, prefixo):
        """Apaga as cópias mais antigas do grupo de `prefixo` (as automáticas contam juntas)."""
        automatica = prefixo in AUTOMATICAS
        prefixos = AUTOMATICAS if automatica else (prefixo,)
        manter = MANTER_AUTOMATICAS if automatica else MANTER[prefixo]
        copias = []
        for nome in os.listdir(self.pasta):
            proprio = next((p for p in prefixos if nome.startswith(p)), None)
            if not proprio or not nome.endswith((".json", ".json.gz")) or not backups.tipo_do_arquivo(nome):
                continue
            if automatica and nome.startswith("dados.backup-manual-"):
                continue
            caminho = os.path.join(self.pasta, nome)
            sem_ext = nome[len(proprio):].split(".")[0]  # a data (ou data e hora) do nome
            try:
                copias.append((sem_ext, os.path.getmtime(caminho), caminho))
            except OSError:
                pass
        for _data, _mtime, caminho in sorted(copias)[:-manter]:
            try:
                os.remove(caminho)
            except OSError:
                pass

    def _copia_do_dia(self, prefixo):
        """Uma cópia por dia com este prefixo (a primeira do dia vale). Devolve o caminho ou None."""
        destino = os.path.join(self.pasta, f"{prefixo}{date.today().isoformat()}{backups.EXTENSAO}")
        try:
            if not os.path.exists(destino) and not os.path.exists(destino[:-3]):  # .json: de uma versão anterior
                self._gravar_copia_completa(destino)
            self._podar_copias(prefixo)
            return destino
        except OSError:
            logging.warning("Não consegui guardar a cópia %s", prefixo, exc_info=True)
            return None

    def copia_antes_de_mesclar(self):
        """Cópia completa antes de aplicar uma sincronização (a primeira de cada dia)."""
        return self._copia_do_dia("dados.antes-da-sinc-")

    def backup_diario(self):
        """Cópia completa do dia. Barato de chamar várias vezes: depois da primeira, só confere o dia."""
        hoje = date.today().isoformat()
        if getattr(self, "_backup_do_dia", None) == hoje:
            return None
        destino = self._copia_do_dia("dados.backup-")
        if destino:
            self._backup_do_dia = hoje
        return destino

    def backup_manual(self):
        """Cópia pedida pelo usuário. Devolve o caminho; levanta OSError se não der para gravar."""
        destino = os.path.join(self.pasta, f"dados.backup-manual-{datetime.now():%Y%m%d-%H%M%S}{backups.EXTENSAO}")
        self._gravar_copia_completa(destino)
        self._podar_copias("dados.backup-manual-")
        return destino

    def listar_backups(self):
        return backups.listar_backups(self.pasta)

    def restaurar_backup(self, caminho):
        """Troca os dados atuais pelos da cópia. Antes, guarda uma cópia dos dados atuais (dá para desfazer).
        Preferências deste aparelho (tema, abas, ordem das recompensas) e a identidade dele são mantidas.
        Retorna (ok, mensagem)."""
        try:
            novo = backups.ler_backup(caminho, VERSAO_DADOS)
        except ValueError as erro:
            return False, str(erro)
        try:
            self._gravar_copia_completa(os.path.join(
                self.pasta, f"dados.antes-de-restaurar-{datetime.now():%Y%m%d-%H%M%S}{backups.EXTENSAO}"))
            self._podar_copias("dados.antes-de-restaurar-")
        except OSError:
            return False, "Não consegui guardar uma cópia dos dados atuais antes de restaurar; nada foi alterado."
        novo = _mesclar(PADRAO, novo)
        for chave in CONFIG_LOCAL:
            novo["config"][chave] = copy.deepcopy(self.d["config"][chave])
        novo["dispositivo_id"] = self.d["dispositivo_id"]
        novo["ultimo_reset"] = copy.deepcopy(self.d["ultimo_reset"])
        self._normalizar(novo)
        antes = self.d
        self.d = novo
        try:
            reconstruir(self.d)
            self._reescrever_eventos = True  # PC: o arquivo de eventos é reescrito por inteiro (no celular não existe)
            self.salvar()
        except Exception:
            logging.exception("Falha ao restaurar a cópia")
            self.d = antes
            self._reescrever_eventos = True
            return False, "Não consegui restaurar essa cópia; os dados atuais foram mantidos."
        return True, "Cópia restaurada. " + backups.resumo(self.d) + "."
