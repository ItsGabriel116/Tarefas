package lista.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Resources;
import android.view.View;
import android.widget.RemoteViews;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Widget "Tarefas" da tela inicial: pontos, o que falta hoje e a meta.
 *
 * O app (Python) grava os textos nas preferências "widget_tarefas" e chama {@link #atualizar(Context)}; o Android
 * também redesenha sozinho a cada 30 minutos. Se o dia gravado não for hoje, o widget pede para abrir o app (os
 * números de ontem não valem mais). Os ids dos recursos são procurados pelo nome (o pacote do R muda com o build).
 */
public class WidgetTarefas extends AppWidgetProvider {
    public static final String PREFS = "widget_tarefas";

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) {
            desenhar(context, manager, id);
        }
    }

    /** Redesenha todos os widgets colocados (chamado pelo app depois de gravar os textos). */
    public static void atualizar(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, WidgetTarefas.class));
        for (int id : ids) {
            desenhar(context, manager, id);
        }
    }

    private static int id(Context context, String nome, String tipo) {
        return context.getResources().getIdentifier(nome, tipo, context.getPackageName());
    }

    private static void desenhar(Context context, AppWidgetManager manager, int widgetId) {
        SharedPreferences p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String hoje = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        boolean emDia = hoje.equals(p.getString("dia", ""));
        String pontos = p.getString("pontos", "–");
        String linha = emDia ? p.getString("linha", "") : "Abra o app para atualizar o dia";
        String meta = emDia ? p.getString("meta", "") : "";

        RemoteViews v = new RemoteViews(context.getPackageName(), id(context, "widget_tarefas", "layout"));
        v.setTextViewText(id(context, "widget_pontos", "id"), pontos);
        v.setTextViewText(id(context, "widget_linha", "id"), linha);
        int idMeta = id(context, "widget_meta", "id");
        v.setTextViewText(idMeta, meta);
        v.setViewVisibility(idMeta, meta.isEmpty() ? View.GONE : View.VISIBLE);

        Intent abrir = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (abrir != null) {
            PendingIntent pi = PendingIntent.getActivity(context, 0, abrir,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            v.setOnClickPendingIntent(id(context, "widget_raiz", "id"), pi);
        }
        manager.updateAppWidget(widgetId, v);
    }
}
