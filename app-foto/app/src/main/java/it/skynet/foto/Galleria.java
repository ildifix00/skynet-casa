package it.skynet.foto;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import java.util.*;

/** Legge album e file dalla galleria del dispositivo. Non modifica e non cancella mai niente. */
class Galleria {
    static class Pezzo { long id, peso, data; String nome, album; boolean video;
        String chiave() { return id + "/" + peso + "/" + data; }
        Uri uri() { return ContentUris.withAppendedId(video ? MediaStore.Video.Media.EXTERNAL_CONTENT_URI : MediaStore.Images.Media.EXTERNAL_CONTENT_URI, id); } }
    static class Album { String id, nome, cartella, dove = ""; int quanti, mancano; }

    static boolean permesso(Context c) {
        if (Build.VERSION.SDK_INT < 33) return ha(c, android.Manifest.permission.READ_EXTERNAL_STORAGE);
        return ha(c, android.Manifest.permission.READ_MEDIA_IMAGES) && ha(c, android.Manifest.permission.READ_MEDIA_VIDEO);
    }
    static boolean ha(Context c, String p) { return c.checkSelfPermission(p) == android.content.pm.PackageManager.PERMISSION_GRANTED; }

    /** Tutti i file, dal più recente. */
    static List<Pezzo> tutti(Context c) {
        List<Pezzo> l = new ArrayList<>();
        Uri u = MediaStore.Files.getContentUri("external");
        String[] col = {"_id", "_size", "date_modified", "_display_name", "bucket_id", "media_type"};
        try (Cursor k = c.getContentResolver().query(u, col, "media_type IN (1,3) AND _size > 0", null, "date_added DESC")) {
            while (k != null && k.moveToNext()) {
                Pezzo x = new Pezzo(); x.id = k.getLong(0); x.peso = k.getLong(1); x.data = k.getLong(2); x.nome = k.getString(3); x.album = k.getString(4); x.video = k.getInt(5) == 3;
                if (x.nome != null && x.album != null) l.add(x);
            }
        }
        return l;
    }
    static List<Album> album(Context c, List<Pezzo> tutti, Set<String> fatti) {
        Map<String, Album> m = new LinkedHashMap<>();
        for (Pezzo x : tutti) { Album a = m.get(x.album); if (a == null) { a = new Album(); a.id = x.album; m.put(x.album, a); } a.quanti++; if (!fatti.contains(x.chiave())) a.mancano++; }
        try (Cursor k = c.getContentResolver().query(MediaStore.Files.getContentUri("external"), new String[]{"bucket_id", "bucket_display_name", "_data"}, "media_type IN (1,3)", null, null)) {
            while (k != null && k.moveToNext()) { Album a = m.get(k.getString(0)); if (a != null && a.nome == null) { a.nome = k.getString(1); String v = k.getString(2); if (v != null && v.lastIndexOf('/') > 0) a.dove = v.substring(0, v.lastIndexOf('/')).replaceFirst("^/storage/emulated/0/", ""); } }
        }
        List<Album> l = new ArrayList<>(m.values()); Map<String, Integer> uguali = new HashMap<>();
        for (Album a : l) { if (a.nome == null) a.nome = "Senza nome"; uguali.merge(Rete.pulito(a.nome).toLowerCase(Locale.ROOT), 1, Integer::sum); }
        // Due cartelle con lo stesso nome devono restare separate anche in PhotoPrism.
        for (Album a : l) { a.cartella = Rete.pulito(a.nome); if (uguali.get(a.cartella.toLowerCase(Locale.ROOT)) > 1) a.cartella += " " + a.id.replace("-", ""); }
        l.sort((a, b) -> b.quanti - a.quanti);
        return l;
    }
}
