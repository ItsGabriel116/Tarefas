"""Parte da camada de dados do CELULAR: ler e gravar o dados.json (este arquivo é só do celular).

O PC tem outro dados_persistencia.py (histórico em arquivo próprio); o resto da camada de dados é compartilhado.
"""

import logging

from regras import (
    PADRAO, VERSAO_DADOS, _mesclar, copy, date, datetime, json, os, pasta_app, re, reconstruir, shutil, uuid,
)


class PersistenciaMixin:
    def __init__(self, caminho=None):
        self.alteracoes = 0  # sobe a cada salvamento (o celular usa para sincronizar logo depois de uma ação)
        self._historico_cache_key = None
        self._historico_cache_value = None
        self._recompensas_cache_key = None
        self._recompensas_cache_value = None
        self.caminho = caminho or os.path.join(pasta_app(), "dados.json")
        self.pasta = os.path.dirname(self.caminho)
        self.aviso_recuperacao = ""  # texto para mostrar ao usuário quando o arquivo de dados estava ilegível
        self.d, migrou = self._carregar()
        if migrou:
            self.salvar()

    def _carregar(self):
        d, versao = None, VERSAO_DADOS
        if os.path.exists(self.caminho):
            try:
                with open(self.caminho, "r", encoding="utf-8") as f:
                    bruto = json.load(f)
                versao = bruto.get("versao_dados", 1)
                d = _mesclar(PADRAO, bruto)
            except (json.JSONDecodeError, OSError):
                destino = self.caminho + ".corrompido"
                if os.path.exists(destino):  # não sobrescreve um arquivo ilegível anterior
                    destino = f"{self.caminho}.corrompido-{datetime.now():%Y%m%d-%H%M%S}"
                try:
                    os.replace(self.caminho, destino)
                except OSError:
                    destino = self.caminho
                self.aviso_recuperacao = (
                    "Não consegui ler o arquivo de dados deste aparelho. O app começou com dados vazios. "
                    "Se o PC estiver pareado, a próxima sincronização traz tudo de volta. "
                    f"Não apague o arquivo {os.path.basename(destino)}: ele pode permitir recuperação manual."
                )
                logging.error("dados.json ilegível; guardado em %s", destino)
        if d is None:
            d, versao = copy.deepcopy(PADRAO), VERSAO_DADOS
        if not d.get("dispositivo_id"):
            d["dispositivo_id"] = uuid.uuid4().hex
        self._normalizar(d)
        migrou = False
        if versao < VERSAO_DADOS:
            self._backup_antes_de_migrar()
            self._migrar_v2(d)
            migrou = True
        d["versao_dados"] = VERSAO_DADOS
        reconstruir(d)
        return d, migrou

    def _backup_antes_de_migrar(self):
        """Guarda uma cópia do arquivo antigo antes de converter para o modelo novo."""
        destino = os.path.join(self.pasta, "dados.antes-da-v5.json")
        if os.path.exists(self.caminho) and not os.path.exists(destino):
            try:
                shutil.copyfile(self.caminho, destino)
            except OSError:
                pass

    def salvar(self):
        self.alteracoes += 1
        tmp = self.caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            # Compacto (sem indentação) e com json.dumps + write: json.dump direto no arquivo usa o codificador em
            # Python puro (~5x mais lento que o codificador em C que o dumps usa). A leitura é a mesma de antes.
            f.write(json.dumps(self.d, ensure_ascii=False, separators=(",", ":")))
            f.flush()
            os.fsync(f.fileno())  # sem isto, a bateria acabando na hora de salvar pode deixar o arquivo vazio
        os.replace(tmp, self.caminho)
