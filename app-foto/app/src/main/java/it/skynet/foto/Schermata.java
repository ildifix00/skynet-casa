package it.skynet.foto;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.text.DateFormat;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class Schermata extends Activity {
    private static final int ROSSO = 0xFFFF3B30, CHIARO = 0xFFF2E9E8, GRIGIO = 0xFFA89795;
    private final Handler h = new Handler(Looper.getMainLooper());
    private LinearLayout corpo, impostazioni, elenco; private TextView stato, ultimo, avviso; private Button carica; private EditText indirizzo, vpn, utente, password, dispositivo;
    private AtomicBoolean freno; private int visti = -1; private boolean leggo;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); Dati d = Dati.di(this);
        ScrollView s = new ScrollView(this); corpo = colonna(); corpo.setPadding(dp(20), dp(20), dp(20), dp(32)); s.addView(corpo); s.setFillViewport(true); setContentView(s);
        s.setOnApplyWindowInsetsListener((v, i) -> { v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(), i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom()); return i; });
        TextView t = testo("SKYNET FOTO", 22, ROSSO); t.setLetterSpacing(.2f); corpo.addView(t);
        stato = testo("", 18, CHIARO); stato.setPadding(0, dp(14), 0, 0); corpo.addView(stato); ultimo = testo("", 13, GRIGIO); corpo.addView(ultimo);
        avviso = testo("", 15, ROSSO); avviso.setPadding(0, dp(10), 0, dp(6)); avviso.setOnClickListener(v -> permessi()); corpo.addView(avviso);
        carica = bottone("Carica ora", v -> { if (Motore.inCorso.get() && freno != null) freno.set(true); else parti(); }); corpo.addView(carica);
        corpo.addView(bottone("Collegamento a PhotoPrism", v -> impostazioni.setVisibility(impostazioni.getVisibility() == View.VISIBLE ? View.GONE : View.VISIBLE)));
        impostazioni = colonna(); corpo.addView(impostazioni);
        indirizzo = campo("Indirizzo in casa", d.indirizzo(), InputType.TYPE_TEXT_VARIATION_URI); vpn = campo("Indirizzo con VPN (Tailscale)", d.vpn(), InputType.TYPE_TEXT_VARIATION_URI); utente = campo("Utente", d.utente(), InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        password = campo("Password per app (WebDAV)", "", InputType.TYPE_TEXT_VARIATION_PASSWORD); if (!d.password().isEmpty()) password.setHint("già salvata");
        dispositivo = campo("Nome di questo dispositivo", d.dispositivo(), InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        Switch m = new Switch(this); m.setText("Usa anche i dati mobili (con VPN accesa)"); m.setTextSize(16); m.setTextColor(CHIARO); m.setMinHeight(dp(52)); m.setChecked(d.mobile());
        m.setOnCheckedChangeListener((v, x) -> { d.p.edit().putBoolean("mobile", x).commit(); Lavoro.riprogramma(this); }); impostazioni.addView(m);
        impostazioni.addView(bottone("Salva e prova", v -> salva())); if (!d.password().isEmpty()) impostazioni.setVisibility(View.GONE);
        TextView a = testo("ALBUM DA CARICARE", 13, GRIGIO); a.setLetterSpacing(.15f); a.setPadding(0, dp(20), 0, dp(4)); corpo.addView(a);
        elenco = colonna(); corpo.addView(elenco);
        Lavoro.programma(this); if (!Galleria.permesso(this)) chiedi();
    }
    @Override protected void onResume() { super.onResume(); visti = -1; h.post(giro); }
    @Override protected void onPause() { super.onPause(); h.removeCallbacks(giro); }
    private final Runnable giro = new Runnable() { @Override public void run() {
        Dati d = Dati.di(Schermata.this); boolean va = Motore.inCorso.get(), ok = Galleria.permesso(Schermata.this); long q = d.p.getLong("quando", 0);
        stato.setText(va && !Motore.stato.isEmpty() ? Motore.stato : d.p.getString("esito", "Scegli gli album da caricare"));
        ultimo.setText(q == 0 ? "" : "Ultimo controllo: " + DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT, Locale.ITALY).format(new Date(q)));
        avviso.setText(ok ? "" : "Serve il permesso per tutte le foto, non solo per alcune. Tocca qui."); avviso.setVisibility(ok ? View.GONE : View.VISIBLE);
        carica.setText(va && freno != null ? "Ferma" : "Carica ora"); carica.setEnabled(!va || freno != null);
        if (ok && !leggo && visti != Motore.giri) aggiorna();
        h.postDelayed(this, 1500);
    } };
    private void aggiorna() {
        leggo = true; visti = Motore.giri;
        new Thread(() -> { List<Galleria.Album> l; try { l = Galleria.album(this, Galleria.tutti(this), Dati.di(this).fatti()); } catch (RuntimeException e) { l = new ArrayList<>(); } List<Galleria.Album> fine = l; h.post(() -> { mostra(fine); leggo = false; }); }).start();
    }
    private void mostra(List<Galleria.Album> l) {
        Set<String> scelti = Dati.di(this).scelti(); 
        if (l.isEmpty()) { elenco.removeAllViews(); elenco.addView(testo("Nessuna foto trovata.", 15, GRIGIO)); return; }
        for (int i = 0; i < l.size(); i++) {
            Galleria.Album a = l.get(i); Switch s; TextView sotto; LinearLayout riga = elenco.getChildAt(i) instanceof LinearLayout ? (LinearLayout) elenco.getChildAt(i) : null;
            if (riga == null) { if (elenco.getChildCount() > i) elenco.removeViewAt(i); riga = colonna(); riga.setPadding(0, dp(6), 0, dp(6)); s = new Switch(this); s.setTextSize(17); s.setTextColor(CHIARO); s.setMinHeight(dp(44)); riga.addView(s); sotto = testo("", 13, GRIGIO); riga.addView(sotto); elenco.addView(riga, i); }
            Switch leva = s = (Switch) riga.getChildAt(0); riga.setOnClickListener(v -> leva.toggle()); sotto = (TextView) riga.getChildAt(1); boolean si = scelti.contains(a.id);
            s.setOnCheckedChangeListener(null); s.setText(a.nome); s.setChecked(si); s.setOnCheckedChangeListener((v, x) -> { Dati.di(this).scegli(a.id, x); aggiorna(); });
            sotto.setText(a.dove + " · " + a.quanti + " file" + (!si ? "" : a.mancano == 0 ? " · tutti caricati" : " · da caricare: " + a.mancano));
        }
        while (elenco.getChildCount() > l.size()) elenco.removeViewAt(elenco.getChildCount() - 1);
    }
    private void parti() { AtomicBoolean f = freno = new AtomicBoolean(); getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        new Thread(() -> { Motore.giro(getApplicationContext(), f); h.post(() -> { freno = null; getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); }); }, "carica").start(); }
    private void salva() {
        Dati d = Dati.di(this); String i = indirizzo.getText().toString().trim(), w = vpn.getText().toString().trim(), u = utente.getText().toString().trim(), n = dispositivo.getText().toString().trim(), scritta = password.getText().toString().trim(), pw = scritta.isEmpty() ? d.password() : scritta;
        if (n.isEmpty()) n = Build.MODEL; String nome = n; stato.setText("Provo il collegamento…");
        new Thread(() -> { String r = null; boolean[] v = {false}; try { v[0] = Rete.trova(getApplicationContext(), i, w, u, pw).tramiteVpn; } catch (Rete.Errore e) { r = e.getMessage(); } catch (Exception e) { r = "PhotoPrism non raggiungibile"; }
            String esito = r; h.post(() -> {
                if (esito == null) { if (!i.equals(d.indirizzo()) || !nome.equals(d.dispositivo())) d.dimentica();
                    d.p.edit().putString("indirizzo", i).putString("vpn", w).putString("utente", u).putString("password", pw).putString("dispositivo", nome).putString("esito", v[0] ? "Collegato tramite VPN" : "Collegato in casa").commit(); password.setText(""); password.setHint("già salvata"); impostazioni.setVisibility(View.GONE); visti = -1; }
                Toast.makeText(this, esito == null ? "Collegato" : esito, Toast.LENGTH_LONG).show(); }); }).start();
    }
    private void chiedi() {
        List<String> p = new ArrayList<>(); if (Build.VERSION.SDK_INT >= 33) { p.add(Manifest.permission.READ_MEDIA_IMAGES); p.add(Manifest.permission.READ_MEDIA_VIDEO); } else p.add(Manifest.permission.READ_EXTERNAL_STORAGE);
        if (Build.VERSION.SDK_INT >= 29) p.add(Manifest.permission.ACCESS_MEDIA_LOCATION); requestPermissions(p.toArray(new String[0]), 1);
    }
    private void permessi() { if (shouldShowRequestPermissionRationale(Build.VERSION.SDK_INT >= 33 ? Manifest.permission.READ_MEDIA_IMAGES : Manifest.permission.READ_EXTERNAL_STORAGE)) chiedi(); else startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))); }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private LinearLayout colonna() { LinearLayout l = new LinearLayout(this); l.setOrientation(LinearLayout.VERTICAL); return l; }
    private TextView testo(String s, int g, int c) { TextView t = new TextView(this); t.setText(s); t.setTextSize(g); t.setTextColor(c); return t; }
    private Button bottone(String s, View.OnClickListener f) { Button b = new Button(this); b.setText(s); b.setAllCaps(false); b.setTextSize(16); b.setTextColor(CHIARO); GradientDrawable g = new GradientDrawable(); g.setColor(0xFF2A1012); g.setStroke(dp(1), ROSSO); g.setCornerRadius(dp(10)); b.setBackground(g); b.setOnClickListener(f); LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, dp(50)); p.topMargin = dp(12); b.setLayoutParams(p); return b; }
    private EditText campo(String nome, String valore, int tipo) { TextView t = testo(nome, 13, GRIGIO); t.setPadding(0, dp(12), 0, 0); impostazioni.addView(t); EditText e = new EditText(this); e.setSingleLine(true); e.setInputType(InputType.TYPE_CLASS_TEXT | tipo); e.setText(valore); e.setTextColor(CHIARO); e.setContentDescription(nome); impostazioni.addView(e); return e; }
}
