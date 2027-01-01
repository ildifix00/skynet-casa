package it.skynet.foto;

import android.net.Uri;
import android.util.Base64;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

/** Caricamento verso PhotoPrism con WebDAV. Solo creazione di cartelle e file: nessuna cancellazione. */
class Rete {
    static class Errore extends IOException { Errore(String m) { super(m); } }
    /** A quell'indirizzo PhotoPrism non c'è: si può provare l'altro. */
    static class Altrove extends Errore { Altrove(String m) { super(m); } }
    static class Fermato extends IOException { }
    interface Avanti { boolean continua(long byteMandati); }
    private final String base, chiave;

    /** Prova prima l'indirizzo di casa, poi quello della VPN. Quello della VPN solo a VPN accesa: senza, 100.x appartiene alla rete dell'operatore. */
    static Rete trova(android.content.Context c, String casa, String vpn, String utente, String password) throws IOException {
        boolean conVpn = Motore.ha(c, android.net.NetworkCapabilities.TRANSPORT_VPN); IOException primo = null;
        if (!casa.isEmpty() && (Motore.wifi(c) || conVpn)) try { Rete r = new Rete(casa, utente, password, false); r.controlla(); return r; } catch (IOException e) { if (e instanceof Errore && !(e instanceof Altrove)) throw e; primo = e; }
        if (!vpn.isEmpty() && conVpn) { Rete r = new Rete(vpn, utente, password, true); try { r.controlla(); return r; } catch (IOException e) { if (e instanceof Errore) throw e; throw new Altrove("PhotoPrism non risponde nemmeno tramite VPN"); } }
        android.util.Log.i("SkynetFoto", "casa: " + primo); throw new Altrove("PhotoPrism non raggiungibile: fuori casa accendi la VPN");
    }
    final boolean tramiteVpn;
    private Rete(String indirizzo, String utente, String password, boolean vpn) throws IOException {
        tramiteVpn = vpn;
        String i = indirizzo.trim().replaceFirst("^http://", "").replaceAll("/+$", "");
        base = "http://" + i; URL u = new URL(base);
        // http senza cifratura: solo indirizzi di casa, o di Tailscale (100.64.0.0/10) che cifra per conto suo.
        InetAddress a = InetAddress.getByName(u.getHost()); byte[] b = a.getAddress(); boolean tailscale = b.length == 4 && b[0] == 100 && (b[1] & 0xC0) == 64;
        if (!a.isSiteLocalAddress() && !(vpn && tailscale)) throw new Errore(vpn ? "L'indirizzo VPN non è valido" : "L'indirizzo di casa non è valido");
        chiave = "Basic " + Base64.encodeToString((utente + ":" + password).getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
    }
    static String pulito(String s) { String r = s.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").replaceAll("^[.\\s]+|[.\\s]+$", ""); return r.isEmpty() ? "_" : r; }
    static String nomeFile(String s) { String r = s.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").replaceAll("^\\.+", "_"); return r.isEmpty() ? "_" : r; }
    private HttpURLConnection apri(String metodo, String percorso, boolean conChiave) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(base + percorso).openConnection(Proxy.NO_PROXY);
        c.setConnectTimeout(tramiteVpn ? 10000 : 4000); c.setReadTimeout(60000); c.setInstanceFollowRedirects(false); c.setRequestMethod(metodo);
        if (conChiave) c.setRequestProperty("Authorization", chiave);
        return c;
    }
    private static String via(String... pezzi) { StringBuilder s = new StringBuilder("/originals"); for (String p : pezzi) s.append('/').append(Uri.encode(p)); return s.toString(); }
    private static void rifiuto(int n) throws Errore {
        if (n == 401 || n == 403) throw new Errore("PhotoPrism rifiuta utente o password");
        if (n == 507) throw new Errore("Disco di PhotoPrism pieno");
        if (n == 429) throw new Errore("Troppi tentativi: riprovo più tardi");
    }
    /** Prima di mandare la password controlla che a quell'indirizzo ci sia davvero PhotoPrism. */
    void controlla() throws IOException {
        HttpURLConnection c = apri("GET", "/api/v1/status", false);
        try { ByteArrayOutputStream o = new ByteArrayOutputStream(); if (c.getResponseCode() == 200) try (InputStream i = c.getInputStream()) { byte[] b = new byte[512]; int n = i.read(b); if (n > 0) o.write(b, 0, n); }
            if (!o.toString().contains("operational")) throw new Altrove("A questo indirizzo non c'è PhotoPrism");
        } finally { c.disconnect(); }
        c = apri("HEAD", "/originals/", true);
        try { int n = c.getResponseCode(); rifiuto(n); if (n >= 500) throw new Errore("PhotoPrism ha un problema (" + n + ")"); } finally { c.disconnect(); }
    }
    /** Peso del file sul server, -1 se non c'è. */
    long peso(String... p) throws IOException {
        HttpURLConnection c = apri("HEAD", via(p), true); c.setRequestProperty("Accept-Encoding", "identity");
        try { int n = c.getResponseCode(); if (n == 404) return -1; rifiuto(n); if (n != 200) throw new Errore("PhotoPrism risponde " + n);
            long l = c.getContentLengthLong(); if (l < 0) throw new Errore("PhotoPrism non dice quanto pesa il file"); return l; } finally { c.disconnect(); }
    }
    static class Voce { String nome; boolean cartella; long peso = -1; }
    /** Contenuto di una cartella del server; vuoto se la cartella non c'è. */
    java.util.List<Voce> elenco(String... p) throws IOException {
        // HttpURLConnection non conosce PROPFIND: richiesta scritta a mano. HTTP/1.0 evita la risposta a pezzi.
        URL u = new URL(base); String qui = via(p); java.util.List<Voce> l = new java.util.ArrayList<>();
        try (Socket s = new Socket(Proxy.NO_PROXY)) {
            s.connect(new InetSocketAddress(u.getHost(), u.getPort() < 0 ? 80 : u.getPort()), tramiteVpn ? 10000 : 5000); s.setSoTimeout(60000);
            s.getOutputStream().write(("PROPFIND " + qui + "/ HTTP/1.0\r\nHost: " + u.getAuthority() + "\r\nAuthorization: " + chiave + "\r\nDepth: 1\r\nContent-Length: 0\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            InputStream i = new BufferedInputStream(s.getInputStream(), 65536); String r = riga(i); if (r.length() < 12) throw new Errore("PhotoPrism non risponde");
            int n = Integer.parseInt(r.substring(9, 12)); if (n == 404) return l; rifiuto(n); if (n != 207) throw new Errore("PhotoPrism non dà l'elenco dei file (" + n + ")");
            while (!riga(i).isEmpty()) { }
            org.xmlpull.v1.XmlPullParser x = android.util.Xml.newPullParser(); x.setFeature(org.xmlpull.v1.XmlPullParser.FEATURE_PROCESS_NAMESPACES, true); x.setInput(i, "UTF-8");
            Voce v = null;
            for (int e = x.next(); e != org.xmlpull.v1.XmlPullParser.END_DOCUMENT; e = x.next()) {
                if (e == org.xmlpull.v1.XmlPullParser.START_TAG) switch (x.getName()) {
                    case "response": v = new Voce(); break;
                    case "href": if (v != null) { String h = x.nextText().replaceAll("/+$", ""); v.nome = Uri.decode(h).equals(Uri.decode(qui)) ? null : Uri.decode(h.substring(h.lastIndexOf('/') + 1)); } break;
                    case "collection": if (v != null) v.cartella = true; break;
                    case "getcontentlength": if (v != null) { String t = x.nextText().trim(); if (!t.isEmpty()) v.peso = Long.parseLong(t); } break;
                } else if (e == org.xmlpull.v1.XmlPullParser.END_TAG && x.getName().equals("response")) { if (v != null && v.nome != null) l.add(v); v = null; }
            }
        } catch (org.xmlpull.v1.XmlPullParserException | NumberFormatException e) { throw new Errore("Elenco dei file incompleto: riprovo più tardi"); }
        return l;
    }
    private static String riga(InputStream i) throws IOException { StringBuilder s = new StringBuilder(); int b; while ((b = i.read()) >= 0 && b != '\n') if (b != '\r') s.append((char) b); return s.toString(); }
    /** Una parte di un file del server, null se non si riesce ad averla. */
    byte[] parte(long da, int quanti, String... p) throws IOException {
        HttpURLConnection c = apri("GET", via(p), true); c.setRequestProperty("Accept-Encoding", "identity"); c.setRequestProperty("Range", "bytes=" + da + "-" + (da + quanti - 1));
        try { int n = c.getResponseCode(); rifiuto(n); if (n != 206) return null; byte[] b = new byte[quanti]; try (InputStream i = c.getInputStream()) { new DataInputStream(i).readFully(b); } return b; } catch (EOFException e) { return null; } finally { c.disconnect(); }
    }
    void cartella(String... p) throws IOException {
        // HttpURLConnection non conosce MKCOL: richiesta scritta a mano.
        URL u = new URL(base);
        try (Socket s = new Socket(Proxy.NO_PROXY)) {
            s.connect(new InetSocketAddress(u.getHost(), u.getPort() < 0 ? 80 : u.getPort()), tramiteVpn ? 10000 : 5000); s.setSoTimeout(20000);
            s.getOutputStream().write(("MKCOL " + via(p) + " HTTP/1.1\r\nHost: " + u.getAuthority() + "\r\nAuthorization: " + chiave + "\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            String r = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.US_ASCII)).readLine();
            if (r == null || r.length() < 12) throw new Errore("PhotoPrism non risponde"); int n = Integer.parseInt(r.substring(9, 12)); rifiuto(n);
            if (n != 201 && n != 405) throw new Errore("Non riesco a creare la cartella (" + n + ")");   // 405: esiste già
        }
    }
    void manda(InputStream da, long peso, Avanti avanti, String... p) throws IOException {
        HttpURLConnection c = apri("PUT", via(p), true); c.setDoOutput(true); c.setFixedLengthStreamingMode(peso); c.setRequestProperty("Content-Type", "application/octet-stream"); c.setReadTimeout(180000);
        try {
            try (OutputStream o = c.getOutputStream()) { byte[] b = new byte[65536]; long t = 0; int n; while ((n = da.read(b)) > 0) { o.write(b, 0, n); t += n; if (!avanti.continua(t)) throw new Fermato(); } }
            int n = c.getResponseCode(); rifiuto(n); if (n < 200 || n > 299) throw new Errore("Caricamento rifiutato (" + n + ")");
        } finally { c.disconnect(); }
    }
}
