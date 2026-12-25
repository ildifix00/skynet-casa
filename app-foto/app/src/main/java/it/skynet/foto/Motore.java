package it.skynet.foto;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.AssetFileDescriptor;
import android.net.*;
import android.os.Build;
import android.provider.MediaStore;
import java.io.*;
import java.text.SimpleDateFormat;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Carica i file mancanti degli album scelti. Un giro alla volta, dal più recente. */
class Motore {
    static final AtomicBoolean inCorso = new AtomicBoolean();
    static volatile String stato = "";
    static volatile int giri;                       // cambia a ogni file caricato: la schermata si aggiorna

    static boolean ha(Context c, int tipo) {
        ConnectivityManager m = c.getSystemService(ConnectivityManager.class); NetworkCapabilities n = m.getNetworkCapabilities(m.getActiveNetwork()); return n != null && n.hasTransport(tipo);
    }
    static boolean wifi(Context c) { return ha(c, NetworkCapabilities.TRANSPORT_WIFI) || ha(c, NetworkCapabilities.TRANSPORT_ETHERNET); }
    /** Perché adesso non si carica, o null se si può. */
    private static String attesa(Context c, Dati d) {
        if (wifi(c)) return null;
        if (!d.mobile()) return "Aspetto il Wi-Fi";
        return ha(c, NetworkCapabilities.TRANSPORT_VPN) ? null : "Fuori casa accendi la VPN";
    }
    static void giro(Context c, AtomicBoolean ferma) {
        if (!inCorso.compareAndSet(false, true)) return;
        Dati d = Dati.di(c); String fine;
        try { fine = lavora(c, d, ferma); }
        catch (Rete.Fermato e) { fine = "In pausa: riprende da solo"; }
        catch (Rete.Errore e) { fine = e.getMessage(); }
        catch (IOException e) { fine = "PhotoPrism non raggiungibile: riprovo più tardi"; }
        catch (RuntimeException e) { android.util.Log.e("SkynetFoto", "giro", e); fine = "Errore: " + e.getClass().getSimpleName(); }
        finally { inCorso.set(false); }
        stato = fine; giri++;
        d.p.edit().putString("esito", fine).putLong("quando", System.currentTimeMillis()).apply();
    }
    private static String lavora(Context c, Dati d, AtomicBoolean ferma) throws IOException {
        if (d.password().isEmpty()) return "Manca la password di PhotoPrism";
        if (!Galleria.permesso(c)) return "Manca il permesso per tutte le foto";
        Set<String> scelti = d.scelti(); if (scelti.isEmpty()) return "Nessun album scelto";
        String no = attesa(c, d); if (no != null) return no;
        Set<String> fatti = d.fatti(); List<Galleria.Pezzo> tutti = Galleria.tutti(c), da = new ArrayList<>();
        Map<String, String> cartelle = new HashMap<>(); for (Galleria.Album a : Galleria.album(c, tutti, fatti)) cartelle.put(a.id, a.cartella);
        for (Galleria.Pezzo x : tutti) if (scelti.contains(x.album) && !fatti.contains(x.chiave())) da.add(x);
        if (da.isEmpty()) return "Tutto al sicuro";
        stato = "Collegamento…"; Rete r = Rete.trova(c, d.indirizzo(), d.vpn(), d.utente(), d.password());
        String disp = Rete.pulito(d.dispositivo()); Set<String> create = new HashSet<>(); int n = 0, saltati = 0;
        for (Galleria.Pezzo x : da) {
            if (ferma.get()) throw new Rete.Fermato();
            if (!d.scelti().contains(x.album)) continue;         // album spento mentre caricava
            if ((no = attesa(c, d)) != null) return no;
            String cart = cartelle.get(x.album); n++; String testa = "Carico " + n + " di " + da.size() + (r.tramiteVpn ? " (VPN)" : ""); stato = testa;
            if (create.isEmpty()) { r.cartella(disp); create.add(""); }
            if (create.add(cart)) r.cartella(disp, cart);
            if (uno(c, d, r, x, disp, cart, ferma, testa)) { d.fatto(x); giri++; } else saltati++;
        }
        return saltati == 0 ? "Tutto al sicuro" : saltati + (saltati == 1 ? " file non leggibile: riprovo più tardi" : " file non leggibili: riprovo più tardi");
    }
    /** Vero se il file è sul server, con il peso giusto. */
    private static boolean uno(Context c, Dati d, Rete r, Galleria.Pezzo x, String disp, String cart, AtomicBoolean ferma, String testa) throws IOException {
        Uri u = x.uri(); if (Build.VERSION.SDK_INT >= 29 && Galleria.ha(c, android.Manifest.permission.ACCESS_MEDIA_LOCATION)) u = MediaStore.setRequireOriginal(u);
        AssetFileDescriptor a; try { a = c.getContentResolver().openAssetFileDescriptor(u, "r"); } catch (IOException | RuntimeException e) { return false; }
        if (a == null) return false;
        try (a) {
            long peso = a.getLength(); if (peso <= 0) return false;
            String nome = Rete.nomeFile(x.nome), qui = disp + "/" + cart + "/"; long la = r.peso(disp, cart, nome);
            if (la == peso) return true;
            SharedPreferences p = d.p;
            // Un nome già usato da un altro file non si sovrascrive mai, a meno che sia un nostro caricamento rimasto a metà.
            if (la >= 0 && !(qui + nome).equals(p.getString("aMeta", ""))) {
                int k = nome.lastIndexOf('.'); String data = new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date(x.data * 1000));
                nome = (k > 0 ? nome.substring(0, k) : nome) + "_" + data + "-" + x.id + (k > 0 ? nome.substring(k) : "");
                la = r.peso(disp, cart, nome); if (la == peso) return true;
                if (la >= 0 && !(qui + nome).equals(p.getString("aMeta", ""))) return false;
            }
            p.edit().putString("aMeta", qui + nome).commit();
            try (InputStream i = a.createInputStream()) {
                long[] ultimo = {0};
                r.manda(i, peso, t -> { long o = System.currentTimeMillis(); if (o - ultimo[0] > 500) { ultimo[0] = o; stato = testa + (peso > 20_000_000 ? " · " + t * 100 / peso + "%" : ""); } return !ferma.get(); }, disp, cart, nome);
            }
            if (r.peso(disp, cart, nome) != peso) throw new Rete.Errore("Un file è arrivato incompleto: riprovo più tardi");
            p.edit().remove("aMeta").commit(); return true;
        }
    }
}
