// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import android.content.Context;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.view.SurfaceHolder;

import org.libsdl.app.SDLActivity;
import org.libsdl.app.SDLSurface;

import java.io.File;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/** One game, in its own process: the host (libmain.so) runs as SDL's main with the arguments the launcher chose. */
public class GameActivity extends SDLActivity {
    static native void nativeSurfaceReady(boolean ready);

    private ParcelFileDescriptor disc;            // held open while the game runs: the host reads /proc/self/fd/N

    @Override protected void onCreate(Bundle state) {
        try {
            String title = getIntent().getStringExtra("title");
            if (title != null) Os.setenv("NIMBUS_GAME_TITLE", title, true);
            Os.setenv("NIMBUS_GAME_ID", getIntent().getStringExtra("game"), true);
            if (Paths.recordSessions(this) && Paths.validSession(getIntent().getStringExtra("replaySession"))
                    && getIntent().getIntExtra("replayMode", 0) == 2) {
                Os.setenv("KAMI_FRAME_LOG", new File(Paths.pgoDir(this), "replay-frames.tsv").getPath(), true);
                Os.setenv("KAMI_TRACE_FIN", "1:100000", true);
                Os.setenv("AURORA_TRACE_XFB", "1", true);
            }
        } catch (Exception ignored) {
        }
        super.onCreate(state);
    }

    @Override protected String[] getLibraries() { return new String[] {"SDL3", "main"}; }

    @Override protected String[] getArguments() {
        String game = getIntent().getStringExtra("game");
        File work = Paths.work(this);
        ArrayList<String> a = new ArrayList<>();
        String session = getIntent().getStringExtra("replaySession");
        boolean replay = session != null && Paths.recordSessions(this) && Paths.validSession(session);
        a.add("--log"); a.add(Paths.log(this, replay).getPath());
        try {
            disc = getContentResolver().openFileDescriptor(Uri.parse(getIntent().getStringExtra("disc")), "r");
        } catch (Exception e) {
            disc = null;
        }
        a.add("--core"); a.add(Paths.core(this, game).getPath());
        // The host opens the same dispatch list as the desktop. Refresh it for every APK update.
        File rels = new File(work, "rel-images.txt");
        try (java.io.InputStream in = getAssets().open("rel-images.txt")) {
            java.nio.file.Files.copy(in, rels.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } catch (java.io.IOException err) {
            throw new IllegalStateException("Unable to prepare the battle modules", err);
        }
        a.add("--rel-images-file"); a.add(rels.getAbsolutePath());
        String idle = getString(R.string.idle_spec).trim();
        if (!idle.isEmpty()) { a.add("--idle"); a.add(idle); }
        a.add("--disc"); a.add(disc != null ? "/proc/self/fd/" + disc.getFd() : "(the disc could not be opened)");
        a.add("--eop"); a.add(new File(getApplicationInfo().nativeLibraryDir, "libsagas_live_graphics.so").getPath());
        a.add("--eop-dir"); a.add(new File(work, "eop").getPath());
        a.add("--target-fps"); a.add("30");
        try {
            File shaders = ShaderSeed.prepare(getCodeCacheDir(), getString(R.string.shader_seed_digest),
                    () -> getAssets().open("shaders/" + ShaderSeed.NAME));
            if (shaders != null) {
                a.add("--shader-seed"); a.add(shaders.getAbsolutePath());
            }
        } catch (java.io.IOException e) {
            android.util.Log.w("yfbk", "Bundled shader seed unavailable. Using device cache.");
        }
        String pack = getIntent().getStringExtra("texturePack");
        if (pack != null && new File(pack).isDirectory()) {
            a.add("--texture-pack"); a.add(pack);
        }
        a.add("--save-dir"); a.add((replay ? Paths.dir(new File(work, "replay-saves"))
                : Paths.saves(this, game)).getPath());
        if (replay) {
            a.add("--replay-session"); a.add(new File(Paths.pgoDir(this), session).getAbsolutePath());
            if (getIntent().getIntExtra("replayMode", 0) == 1) a.add("--uncapped");
        } else if (Paths.recordSessions(this) && getIntent().getBooleanExtra("recordSession", false)) {
            SimpleDateFormat fmt = new SimpleDateFormat("yyyyMMdd-HHmmss-SSS", Locale.US);
            fmt.setTimeZone(TimeZone.getTimeZone("UTC"));
            File krec = new File(Paths.pgoDir(this), game + "-" + fmt.format(new Date()) + ".krec");
            a.add("--record-session"); a.add(krec.getAbsolutePath());
        }
        return a.toArray(new String[0]);
    }

    /** The drawing surface's coming and going goes to the renderer (it draws only while there is one). */
    @Override protected SDLSurface createSDLSurface(Context context) {
        return new SDLSurface(context) {
            @Override public void surfaceCreated(SurfaceHolder holder) { super.surfaceCreated(holder); nativeSurfaceReady(true); }
            @Override public void surfaceDestroyed(SurfaceHolder holder) { nativeSurfaceReady(false); super.surfaceDestroyed(holder); }
        };
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        try { if (disc != null) disc.close(); } catch (Exception ignored) { }
        System.exit(0);   // the next game starts in a fresh process
    }
}
