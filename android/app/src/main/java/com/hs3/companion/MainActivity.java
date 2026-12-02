package com.hs3.companion;

import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import android.util.Base64;
import android.widget.Toast;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** Abre o HS3 Companion do PC dentro de um app. Na primeira vez procura o PC na rede de casa. */
public class MainActivity extends Activity {
    private static final String INICIO = "file:///android_asset/inicio.html";
    private WebView web;
    private SharedPreferences prefs;
    // 02/12: voz dos avisos no celular. O WebView do Android não tem a voz do navegador (speechSynthesis),
    // então o app fala pela voz do próprio Android (a página chama HS3.falar(texto)).
    private TextToSpeech voz;
    private boolean vozPronta = false;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(Color.parseColor("#3a2316"));
        prefs = getSharedPreferences("hs3", MODE_PRIVATE);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#3a2316"));
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setTextZoom(100);   // ignora a letra grande do sistema: o app já tem tamanhos próprios
        CookieManager.getInstance().setAcceptCookie(true);
        web.addJavascriptInterface(new Ponte(), "HS3");
        voz = new TextToSpeech(this, st -> {
            if (st == TextToSpeech.SUCCESS) {
                int r = voz.setLanguage(new Locale("pt", "BR"));
                vozPronta = r != TextToSpeech.LANG_MISSING_DATA && r != TextToSpeech.LANG_NOT_SUPPORTED;
                if (!vozPronta) vozPronta = voz.setLanguage(Locale.getDefault()) >= 0;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView v, WebResourceRequest req, WebResourceError err) {
                // o PC não respondeu (desligado, outro Wi-Fi, app fechado): volta para a tela de procurar
                if (req.isForMainFrame() && !req.getUrl().toString().startsWith("file:")) {
                    v.loadUrl(INICIO + "?erro=1");
                }
            }
        });
        String salvo = prefs.getString("url", "");
        web.loadUrl(salvo.isEmpty() ? INICIO : salvo);
        // 02/12: avisos em segundo plano precisam mostrar notificação (Android 13+ pede licença uma vez)
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 7);
        }
    }

    // 02/12: na tela, quem fala é a página; fora da tela (outro app, tela apagada), o serviço AvisosService.
    // A página fica parada fora da tela para não falar junto com o serviço.
    @Override
    protected void onStart() {
        super.onStart();
        AvisosService.desligar(this);
        if (web != null) { web.onResume(); web.resumeTimers(); }
    }

    @Override
    protected void onStop() {
        super.onStop();
        if (web != null) { web.onPause(); web.pauseTimers(); }
        if (prefs.getBoolean("fundo", true) && !prefs.getString("url", "").isEmpty()) AvisosService.ligar(this);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (voz != null) voz.shutdown();
        super.onDestroy();
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    class Ponte {
        @JavascriptInterface
        public String ips() {
            List<String> l = new ArrayList<>();
            try {
                for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                    if (!n.isUp() || n.isLoopback()) continue;
                    for (InetAddress a : Collections.list(n.getInetAddresses())) {
                        if (a instanceof Inet4Address) l.add(a.getHostAddress());
                    }
                }
            } catch (Exception ignored) { }
            return String.join(",", l);
        }

        @JavascriptInterface
        public boolean podeFalar() { return vozPronta; }

        // 02/12: liga/desliga os avisos em segundo plano (Ajustes do app no celular)
        @JavascriptInterface
        public boolean fundoLigado() { return prefs.getBoolean("fundo", true); }

        @JavascriptInterface
        public void ligarFundo(boolean sim) { prefs.edit().putBoolean("fundo", sim).apply(); }

        @JavascriptInterface
        public void falar(String texto) {
            if (vozPronta && texto != null) voz.speak(texto, TextToSpeech.QUEUE_FLUSH, null, "hs3");
        }

        // 02/12: compartilhar imagem (card da semana, troféu). O WebView não tem o "compartilhar" do navegador:
        // a imagem vai para a Galeria (Imagens/HS3) e abre a lista do Android (WhatsApp, Instagram…).
        @JavascriptInterface
        public void compartilharImagem(String base64, String nome, String titulo) {
            try {
                String b64 = base64.contains(",") ? base64.substring(base64.indexOf(',') + 1) : base64;
                byte[] dados = Base64.decode(b64, Base64.DEFAULT);
                boolean png = nome != null && nome.toLowerCase().endsWith(".png");
                String tipo = png ? "image/png" : "image/jpeg";
                Uri uri;
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.Images.Media.DISPLAY_NAME, nome);
                    v.put(MediaStore.Images.Media.MIME_TYPE, tipo);
                    v.put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/HS3");
                    uri = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
                    if (uri == null) throw new Exception("sem espaço na galeria");
                    try (OutputStream o = getContentResolver().openOutputStream(uri)) { o.write(dados); }
                } else {
                    android.graphics.Bitmap bm = android.graphics.BitmapFactory.decodeByteArray(dados, 0, dados.length);
                    String u = MediaStore.Images.Media.insertImage(getContentResolver(), bm, nome, titulo);
                    if (u == null) throw new Exception("galeria indisponível");
                    uri = Uri.parse(u);
                }
                Intent it = new Intent(Intent.ACTION_SEND);
                it.setType(tipo);
                it.putExtra(Intent.EXTRA_STREAM, uri);
                if (titulo != null) it.putExtra(Intent.EXTRA_TEXT, titulo);
                it.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                final Intent esc = Intent.createChooser(it, "Compartilhar");
                runOnUiThread(() -> startActivity(esc));
            } catch (Exception e) {
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "Não deu para compartilhar: " + e.getMessage(), Toast.LENGTH_LONG).show());
            }
        }

        @JavascriptInterface
        public String salvo() { return prefs.getString("url", ""); }

        @JavascriptInterface
        public void abrir(final String url) {
            prefs.edit().putString("url", url).apply();
            runOnUiThread(() -> web.loadUrl(url));
        }

        @JavascriptInterface
        public void esquecer() {
            prefs.edit().remove("url").apply();
            runOnUiThread(() -> web.loadUrl(INICIO));
        }
    }
}
