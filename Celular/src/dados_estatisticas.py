"""Parte da camada de dados: estatisticas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from regras import (
    date, timedelta,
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
