package com.hs3.companion;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.PowerManager;
import android.speech.tts.TextToSpeech;
import android.webkit.CookieManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;

/**
 * 02/12 (pedido do usuário: "o app do celular avisar mesmo em segundo plano").
 * Com o app fora da tela (outro app aberto ou tela apagada), este serviço pergunta ao app do PC os avisos novos
 * (/api/avisos) a cada 3 s, fala os que têm voz (voz do Android) e mostra uma notificação de cada um.
 * Liga quando o app sai da tela e desliga quando ele volta (aí quem fala é a própria página, sem repetir).
 */
public class AvisosService extends Service {
    static final String CANAL_FIXO = "hs3_fundo";
    static final String CANAL_AVISOS = "hs3_avisos";
    private static final int ID_FIXO = 1;
    private static final long INTERVALO_MS = 3000;

    private HandlerThread linha;
    private Handler h;
    private TextToSpeech voz;
    private boolean vozPronta = false;
    private double desde = 0;
    private int idAviso = 100;
    private int falhas = 0;
    private PowerManager.WakeLock wake;
    private WifiManager.WifiLock wifi;
    private SharedPreferences prefs;

    static void ligar(Context c) {
        Intent it = new Intent(c, AvisosService.class);
        try {
            if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(it);
            else c.startService(it);
        } catch (Exception ignored) { }
    }

    static void desligar(Context c) {
        try { c.stopService(new Intent(c, AvisosService.class)); } catch (Exception ignored) { }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        prefs = getSharedPreferences("hs3", MODE_PRIVATE);
        canais();
        Notification n = fixa("Avisos da caçada ligados", "O HS3 Companion avisa aqui mesmo com o app fechado.");
        if (Build.VERSION.SDK_INT >= 29) startForeground(ID_FIXO, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        else startForeground(ID_FIXO, n);
        voz = new TextToSpeech(this, st -> {
            if (st == TextToSpeech.SUCCESS) {
                int r = voz.setLanguage(new Locale("pt", "BR"));
                vozPronta = r != TextToSpeech.LANG_MISSING_DATA && r != TextToSpeech.LANG_NOT_SUPPORTED;
                if (!vozPronta) vozPronta = voz.setLanguage(Locale.getDefault()) >= 0;
            }
        });
        try {   // tela apagada: o celular não pode dormir o Wi-Fi nem o processador enquanto você caça
            PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
            wake = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hs3:avisos");
            wake.acquire(6 * 60 * 60 * 1000L);
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
            wifi = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "hs3:avisos");
            wifi.acquire();
        } catch (Exception ignored) { }
        linha = new HandlerThread("hs3-avisos");
        linha.start();
        h = new Handler(linha.getLooper());
        desde = System.currentTimeMillis() / 1000.0;    // só o que chegar daqui para frente
        h.post(this::perguntar);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && "parar".equals(intent.getAction())) {     // botão "Desligar" da notificação fixa
            stopForeground(true);
            stopSelf();
            return START_NOT_STICKY;
        }
        return START_STICKY;
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public void onDestroy() {
        if (h != null) h.removeCallbacksAndMessages(null);
        if (linha != null) linha.quitSafely();
        if (voz != null) voz.shutdown();
        try { if (wake != null && wake.isHeld()) wake.release(); } catch (Exception ignored) { }
        try { if (wifi != null && wifi.isHeld()) wifi.release(); } catch (Exception ignored) { }
        super.onDestroy();
    }

    private void perguntar() {
        String base = prefs.getString("url", "");
        try {
            if (base.isEmpty()) return;
            URL u = new URL(base);
            String raiz = u.getProtocol() + "://" + u.getHost() + (u.getPort() > 0 ? ":" + u.getPort() : "");
            HttpURLConnection con = (HttpURLConnection) new URL(raiz + "/api/avisos?desde=" + desde).openConnection();
            con.setConnectTimeout(4000);
            con.setReadTimeout(4000);
            String ck = CookieManager.getInstance().getCookie(raiz);
            if (ck != null) con.setRequestProperty("Cookie", ck);
            if (con.getResponseCode() != 200) throw new Exception("http " + con.getResponseCode());
            InputStream in = con.getInputStream();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            in.close();
            JSONObject r = new JSONObject(out.toString("UTF-8"));
            JSONArray l = r.optJSONArray("avisos");
            if (l != null) {
                for (int i = 0; i < l.length(); i++) {
                    JSONObject a = l.getJSONObject(i);
                    desde = Math.max(desde, a.optDouble("ts", desde));
                    avisar(a.optString("titulo", ""), a.optString("texto", ""), a.optBoolean("falar", false));
                }
            }
            if (falhas > 0) {
                falhas = 0;
                atualizarFixa("Avisos da caçada ligados", "O HS3 Companion avisa aqui mesmo com o app fechado.");
            }
        } catch (Exception e) {
            falhas++;
            if (falhas == 5) atualizarFixa("Sem resposta do PC", "Confira se o HS3 Companion está aberto no PC e o celular no mesmo Wi-Fi.");
        } finally {
            if (h != null) h.postDelayed(this::perguntar, falhas >= 5 ? INTERVALO_MS * 3 : INTERVALO_MS);
        }
    }

    private void avisar(String titulo, String texto, boolean falar) {
        if (texto == null || texto.isEmpty()) return;
        String limpo = texto.replace("$", " ").replaceAll("\\s+", " ");
        if (falar && vozPronta) voz.speak(limpo, TextToSpeech.QUEUE_ADD, null, "hs3" + idAviso);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CANAL_AVISOS) : new Notification.Builder(this);
        b.setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle(titulo.isEmpty() ? "HS3 Companion" : titulo)
                .setContentText(limpo)
                .setStyle(new Notification.BigTextStyle().bigText(limpo))
                .setAutoCancel(true)
                .setContentIntent(abrirApp());
        if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_HIGH);
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        nm.notify(idAviso++, b.build());
        if (idAviso > 140) idAviso = 100;
    }

    private PendingIntent abrirApp() {
        Intent it = new Intent(this, MainActivity.class);
        it.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(this, 0, it, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private Notification fixa(String titulo, String texto) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CANAL_FIXO) : new Notification.Builder(this);
        Intent parar = new Intent(this, AvisosService.class).setAction("parar");
        PendingIntent pp = PendingIntent.getService(this, 1, parar, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        b.setSmallIcon(R.mipmap.ic_launcher).setContentTitle(titulo).setContentText(texto)
                .setOngoing(true).setContentIntent(abrirApp());
        b.addAction(new Notification.Action.Builder(null, "Desligar", pp).build());
        return b.build();
    }

    private void atualizarFixa(String titulo, String texto) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        nm.notify(ID_FIXO, fixa(titulo, texto));
    }

    private void canais() {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        NotificationChannel fixo = new NotificationChannel(CANAL_FIXO, "Avisos em segundo plano (ligado)", NotificationManager.IMPORTANCE_LOW);
        fixo.setShowBadge(false);
        nm.createNotificationChannel(fixo);
        NotificationChannel av = new NotificationChannel(CANAL_AVISOS, "Avisos da caçada", NotificationManager.IMPORTANCE_HIGH);
        av.setSound(null, null);          // quem fala é a voz do Android (sem o som da notificação por cima)
        nm.createNotificationChannel(av);
    }
}
