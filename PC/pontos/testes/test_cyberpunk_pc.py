"""Tema Cyberpunk do PC com a cara do celular: cantos cortados, contorno vermelho e "€$" no lugar da moeda."""
import unittest

import ui_base
from ui_base import desenhar_canto, desenhar_etiqueta, desenhar_eurodolar


class CyberpunkPcTests(unittest.TestCase):
    def tearDown(self):
        ui_base._CANTOS_CORTADOS = False

    def test_canto_cortado_e_reto_na_diagonal(self):
        img = desenhar_canto("se", 10, (10, 10, 13), cortado=True)
        lado = img.width
        alfa = img.getchannel("A")
        self.assertEqual(alfa.getpixel((1, 1)), 255)                 # bem no canto: fora do cartão
        self.assertEqual(alfa.getpixel((lado - 2, lado - 2)), 0)     # perto do miolo: dentro
        # a fronteira é a reta x + y = lado: na diagonal, logo antes do meio ainda é fora e logo depois é dentro
        meio = lado // 2
        self.assertEqual(alfa.getpixel((meio - 3, meio - 3)), 255)
        self.assertEqual(alfa.getpixel((meio + 2, meio + 2)), 0)
        # no canto redondo esse mesmo ponto (antes do meio) já é dentro do cartão: o arco passa bem mais perto
        redondo = desenhar_canto("se", 10, (10, 10, 13)).getchannel("A")
        self.assertEqual(redondo.getpixel((meio - 3, meio - 3)), 0)

    def test_canto_cortado_com_contorno_e_espelhado(self):
        se = desenhar_canto("se", 10, (10, 10, 13), (122, 37, 54), cortado=True)
        id_ = desenhar_canto("id", 10, (10, 10, 13), (122, 37, 54), cortado=True)
        self.assertEqual(se.transpose(0).transpose(1).tobytes(), id_.tobytes())  # 0/1 = espelho horizontal/vertical
        perto = [px for px in se.getdata() if px[3] == 255 and all(abs(a - b) <= 10 for a, b in zip(px, (122, 37, 54)))]
        self.assertTrue(perto)  # a faixa do contorno vermelho está lá (a redução suaviza um pouco a cor)

    def test_eurodolar_amarelo_e_mais_largo_que_alto(self):
        img, larg = desenhar_eurodolar(16)
        self.assertEqual(img.height, 16 * 3)
        self.assertGreater(larg, 16)
        visiveis = [px for px in img.getdata() if px[3] > 200]
        self.assertTrue(visiveis)
        r, g, b = max(visiveis, key=lambda p: p[3])[:3]
        self.assertTrue(all(abs(x - y) <= 12 for x, y in zip((r, g, b), (0xD9, 0xC9, 0x3B))), (r, g, b))  # amarelo
        preto, _ = desenhar_eurodolar(16, cor=ui_base.CYBER_PRETO)
        self.assertNotEqual(preto.tobytes(), img.tobytes())

    def test_etiqueta_muda_no_cyberpunk_e_volta_depois(self):
        args = ("+5", 13, (230, 230, 230), (90, 90, 90), 26)
        comum, _l, _a = desenhar_etiqueta(*args, moeda=True)
        ui_base._CANTOS_CORTADOS = True
        cyber, _l2, _a2 = desenhar_etiqueta(*args, moeda=True)
        ui_base._CANTOS_CORTADOS = False
        de_novo, _l3, _a3 = desenhar_etiqueta(*args, moeda=True)
        self.assertNotEqual(comum.tobytes(), cyber.tobytes())
        self.assertEqual(comum.tobytes(), de_novo.tobytes())

    def test_raio_ui(self):
        self.assertEqual(ui_base.raio_ui(12), 12)
        ui_base._CANTOS_CORTADOS = True
        self.assertEqual(ui_base.raio_ui(12), 2)

    def test_aplicar_tema_liga_e_desliga(self):
        ui_base.aplicar_tema({"modo": "dark", "cor": "#3B8ED0", "estilo": "cyberpunk"})
        self.assertTrue(ui_base.cyberpunk_ativo())
        ui_base.aplicar_tema({"modo": "dark", "cor": "#3B8ED0"})
        self.assertFalse(ui_base.cyberpunk_ativo())


if __name__ == "__main__":
    unittest.main()
