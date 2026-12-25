package it.skynet.foto;

import android.content.*;
import android.database.Cursor;
import android.database.sqlite.*;
import android.os.Build;
import java.util.*;

/** Impostazioni, album scelti ed elenco dei file già caricati. Tutto resta nella memoria privata dell'app. */
class Dati extends SQLiteOpenHelper {
    private static Dati unico;
    final SharedPreferences p;
    static synchronized Dati di(Context c) { if (unico == null) unico = new Dati(c.getApplicationContext()); return unico; }
    private Dati(Context c) { super(c, "caricati.db", null, 1); p = c.getSharedPreferences("impostazioni", Context.MODE_PRIVATE); }
    @Override public void onCreate(SQLiteDatabase d) { d.execSQL("CREATE TABLE fatti(id INTEGER, peso INTEGER, data INTEGER, PRIMARY KEY(id, peso, data)) WITHOUT ROWID"); }
    @Override public void onUpgrade(SQLiteDatabase d, int da, int a) { }

    String indirizzo() { return p.getString("indirizzo", "@@IP_RASPBERRY@@:2342"); }
    String vpn() { return p.getString("vpn", ""); }
    boolean mobile() { return p.getBoolean("mobile", false); }
    String utente() { return p.getString("utente", "admin"); }
    String password() { return p.getString("password", ""); }
    String dispositivo() { return p.getString("dispositivo", Build.MODEL); }
    Set<String> scelti() { return new HashSet<>(p.getStringSet("album", Collections.emptySet())); }
    synchronized void scegli(String album, boolean si) { Set<String> s = scelti(); if (si) s.add(album); else s.remove(album); p.edit().putStringSet("album", s).commit(); }

    Set<String> fatti() {
        Set<String> s = new HashSet<>();
        try (Cursor c = getReadableDatabase().rawQuery("SELECT id, peso, data FROM fatti", null)) { while (c.moveToNext()) s.add(c.getLong(0) + "/" + c.getLong(1) + "/" + c.getLong(2)); }
        return s;
    }
    void fatto(Galleria.Pezzo x) { getWritableDatabase().execSQL("INSERT OR IGNORE INTO fatti VALUES(?,?,?)", new Object[]{x.id, x.peso, x.data}); }
    /** Cambiando server o nome del dispositivo si ricontrolla tutto: i file già presenti non vengono ricaricati. */
    void dimentica() { getWritableDatabase().execSQL("DELETE FROM fatti"); }
}
