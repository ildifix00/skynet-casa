package it.skynet.foto;

import android.app.job.*;
import android.content.*;
import android.provider.MediaStore;
import java.util.concurrent.atomic.AtomicBoolean;

/** Lavoro in sottofondo: parte quando arriva una foto nuova e comunque ogni ora, in Wi-Fi (o con i dati mobili, se scelto) e con batteria non scarica. */
public class Lavoro extends JobService {
    static final int ORARIO = 1, NOVITA = 2;
    private final java.util.Map<Integer, AtomicBoolean> freni = new java.util.concurrent.ConcurrentHashMap<>();

    private static JobInfo.Builder base(Context c, int n) { return new JobInfo.Builder(n, new ComponentName(c, Lavoro.class)).setRequiredNetworkType(Dati.di(c).mobile() ? JobInfo.NETWORK_TYPE_ANY : JobInfo.NETWORK_TYPE_UNMETERED).setRequiresBatteryNotLow(true); }
    static void programma(Context c) {
        JobScheduler s = c.getSystemService(JobScheduler.class);
        if (s.getPendingJob(ORARIO) == null) s.schedule(base(c, ORARIO).setPeriodic(3600_000L).setPersisted(true).build());
        if (s.getPendingJob(NOVITA) == null) novita(c);
    }
    /** Dopo un cambio della scelta sui dati mobili. */
    static void riprogramma(Context c) { c.getSystemService(JobScheduler.class).cancelAll(); programma(c); }
    private static void novita(Context c) {
        JobInfo.Builder b = base(c, NOVITA).setTriggerContentUpdateDelay(15_000).setTriggerContentMaxDelay(300_000);
        for (android.net.Uri u : new android.net.Uri[]{MediaStore.Images.Media.EXTERNAL_CONTENT_URI, MediaStore.Video.Media.EXTERNAL_CONTENT_URI}) b.addTriggerContentUri(new JobInfo.TriggerContentUri(u, JobInfo.TriggerContentUri.FLAG_NOTIFY_FOR_DESCENDANTS));
        c.getSystemService(JobScheduler.class).schedule(b.build());
    }
    @Override public boolean onStartJob(JobParameters p) {
        AtomicBoolean f = new AtomicBoolean(); freni.put(p.getJobId(), f);
        new Thread(() -> { Motore.giro(this, f); if (!f.get()) { jobFinished(p, false); if (p.getJobId() == NOVITA) novita(this); } }, "carica").start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters p) { AtomicBoolean f = freni.remove(p.getJobId()); if (f != null) f.set(true); return true; }
}
