package it.skynet.foto;

import android.content.*;

public class Avvio extends BroadcastReceiver { @Override public void onReceive(Context c, Intent i) { Lavoro.programma(c); } }
