"""Parte da camada de dados: imagens.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from regras import (
    FOTO_MAX, FOTO_PROPORCAO, Image, ImageOps, LADO_ORIGINAL, PASTA_IMAGENS, caixa_maxima,
    caixa_valida, os, shutil, uuid,
)


class ImagensMixin:
    def caminho_imagem(self, rel):
        return os.path.join(self.pasta, rel)

    def importar_imagem(self, origem, max_lado=512):
        """Copia a imagem (reduzida) para a pasta 'imagens' ao lado dos dados. Retorna o caminho relativo.
        Levanta exceção se o arquivo não for uma imagem válida."""
        if Image is None:  # sem biblioteca de imagens: copia o arquivo como está
            ext = os.path.splitext(origem)[1].lower() or ".jpg"
            os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
            rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{ext}"
            shutil.copyfile(origem, self.caminho_imagem(rel))
            return rel
        with Image.open(origem) as im:
            im = ImageOps.exif_transpose(im)
            tem_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
            im = im.convert("RGBA" if tem_alpha else "RGB")
            im.thumbnail((max_lado, max_lado))
            os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
            rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{'.png' if tem_alpha else '.jpg'}"
            if tem_alpha:
                im.save(self.caminho_imagem(rel))
            else:
                im.save(self.caminho_imagem(rel), quality=90)
        return rel

    def _abrir_origem(self, origem, max_lado):
        im = Image.open(origem)
        im = ImageOps.exif_transpose(im)
        tem_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        im = im.convert("RGBA" if tem_alpha else "RGB")
        im.thumbnail((max_lado, max_lado))
        return im

    def _salvar_imagem(self, im):
        """Salva a imagem na pasta 'imagens' (PNG se tiver transparência, senão JPG). Retorna o caminho relativo."""
        os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
        tem_alpha = im.mode == "RGBA"
        rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{'.png' if tem_alpha else '.jpg'}"
        if tem_alpha:
            im.save(self.caminho_imagem(rel))
        else:
            im.save(self.caminho_imagem(rel), quality=90)
        return rel

    @staticmethod
    def _recortar(im, caixa):
        """Recorta a imagem pela caixa (frações) e reduz ao tamanho de foto, sem ampliar."""
        larg, alt = im.size
        e, t, d, b = caixa
        # garante a proporção 3:4 (mantém o centro e a largura da caixa) e que ela cabe dentro da imagem
        w = (d - e) * larg
        h = w / FOTO_PROPORCAO
        if h > alt:
            h = alt
            w = h * FOTO_PROPORCAO
        x0 = min(max((e + d) / 2 * larg - w / 2, 0), larg - w)
        y0 = min(max((t + b) / 2 * alt - h / 2, 0), alt - h)
        foto = im.crop((round(x0), round(y0), round(x0 + w), round(y0 + h)))
        if foto.width > FOTO_MAX[0] or foto.height > FOTO_MAX[1]:
            foto.thumbnail(FOTO_MAX, Image.Resampling.LANCZOS)
        return foto

    def importar_foto(self, origem, caixa=None):
        """Foto de recompensa: guarda o original (para poder reajustar depois) e a versão recortada em 3:4.
        'caixa' = (esq, topo, dir, base) em frações do original; sem ela, recorta o centro.
        Retorna (foto, original, caixa). Levanta exceção se o arquivo não for uma imagem válida."""
        if Image is None:
            rel = self.importar_imagem(origem)
            return rel, None, None
        with self._abrir_origem(origem, LADO_ORIGINAL) as im:
            if not caixa_valida(caixa):
                caixa = caixa_maxima(*im.size)
            foto = self._salvar_imagem(self._recortar(im, caixa))
            original = self._salvar_imagem(im)
        return foto, original, tuple(round(float(x), 5) for x in caixa)

    def fonte_do_recorte(self, rel_imagem, rel_original, recorte):
        """O que abrir para (re)ajustar: (caminho_relativo, caixa_inicial). Usa o original guardado, se existir;
        senão a própria foto (de versões antigas, ainda sem recorte, ou vinda de outro aparelho)."""
        if rel_original and os.path.exists(self.caminho_imagem(rel_original)):
            return rel_original, (recorte if caixa_valida(recorte) else None)
        return rel_imagem, None

    def reajustar_foto(self, id_, caixa):
        """Refaz o recorte da recompensa a partir do original (ou da foto atual, se não houver original)."""
        r = self._achar("recompensas", id_)
        if not r or not r.get("imagem") or Image is None:
            return False
        fonte, _ = self.fonte_do_recorte(r["imagem"], r.get("imagem_original"), r.get("recorte"))
        with self._abrir_origem(self.caminho_imagem(fonte), LADO_ORIGINAL) as im:
            if not caixa_valida(caixa):
                caixa = caixa_maxima(*im.size)
            nova = self._salvar_imagem(self._recortar(im, caixa))
        if r["imagem"] != fonte:
            self._apagar_imagem(r["imagem"])  # a foto recortada antiga; o original continua guardado
        r["imagem"], r["imagem_original"] = nova, fonte
        r["recorte"] = [round(float(x), 5) for x in caixa]
        self._tocar(r)
        self.salvar()
        return True

    def _apagar_imagem(self, rel):
        if rel:
            try:
                os.remove(self.caminho_imagem(rel))
            except OSError:
                pass
