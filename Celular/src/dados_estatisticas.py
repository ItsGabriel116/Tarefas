"""Parte da camada de dados: estatisticas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from regras import (
    _analisar, chave_nome, date, timedelta,
)


class EstatisticasMixin:
    def info_estatisticas(self):
        e = self.d["estatisticas"]
        return {
            "saldo": self.d["pontos"],
            "equivalente_reais": self.d["pontos"] * self.taxa,
            "total_ganho": e["total_ganho"],
            "total_gasto": e["total_gasto"],
            "tarefas": e["tarefas"],
            "resgates": e["resgates"],
            "sequencia_atual": self.sequencia_atual(),
            "melhor_sequencia": max(self.d["sequencia"]["melhor"], self.sequencia_atual()),
        }

    def serie_dias(self, n=14):
        """[(rótulo, pontos ganhos)] dos últimos n dias, do mais antigo ao mais novo."""
        hoje = date.today()
        dias = self.d["estatisticas"]["dias"]
        saida = []
        for k in range(n - 1, -1, -1):
            dia = hoje - timedelta(days=k)
            saida.append((dia.strftime("%d/%m"), dias.get(dia.isoformat(), {}).get("ganhos", 0)))
        return saida

    def serie_semanas(self, n=8):
        """[(rótulo, pontos ganhos)] das últimas n semanas (a atual por último)."""
        dias = self.d["estatisticas"]["dias"]
        atual = self._inicio_semana_de(date.today())
        saida = []
        for k in range(n - 1, -1, -1):
            inicio = atual - timedelta(days=7 * k)
            total = sum(
                dias.get((inicio + timedelta(days=i)).isoformat(), {}).get("ganhos", 0) for i in range(7)
            )
            saida.append((inicio.strftime("%d/%m"), total))
        return saida

    def frequencia_semanais(self, anteriores=4):
        """Quantas vezes cada tarefa semanal foi feita nesta semana e a média das `anteriores` semanas antes dela
        (conta reativações e semanais com limite). [{'nome', 'esta_semana', 'media'}], em ordem de nome."""
        semanais = [t for t in self.d["tarefas"] if t.get("tipo") == "semanal"]
        if not semanais:
            return []
        atual = self._inicio_semana_de(date.today())
        semanas = [(atual - timedelta(days=7 * k)).isoformat() for k in range(anteriores + 1)]
        ids = {t["id"] for t in semanais}
        cont = {}
        for e in _analisar(self.d)[0]:
            if e["tipo"] != "concluir" or e.get("tarefa") not in ids:
                continue
            per = e.get("periodo", "")
            semana = per[4:14] if per.startswith("l:s:") else (per[2:12] if per.startswith("s:") else None)
            if semana in semanas:
                k = (e["tarefa"], semana)
                cont[k] = cont.get(k, 0) + 1
        saida = []
        for t in sorted(semanais, key=lambda t: chave_nome(t["nome"])):
            antes = [cont.get((t["id"], s), 0) for s in semanas[1:]]
            saida.append({"nome": t["nome"], "esta_semana": cont.get((t["id"], semanas[0]), 0),
                          "media": sum(antes) / len(antes) if antes else 0.0})
        return saida
