// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import android.content.Context;

import java.io.File;

/** The app's work folder, laid out as ../work is on the desktop: <id>/core, saves/<id>, eop, logs. */
final class Paths {
    private Paths() { }

    static File work(Context c) { return dir(new File(c.getFilesDir(), "work")); }
    static boolean bundled(Context c) { return c.getResources().getBoolean(R.bool.bundled_cores); }
    static boolean recordSessions(Context c) { return c.getResources().getBoolean(R.bool.record_sessions); }
    static File core(Context c, String game) {
        if (bundled(c)) return new File(c.getApplicationInfo().nativeLibraryDir, "lib" + game + ".so");
        return new File(dir(new File(work(c), game + "/core")), game + ".so");
    }
    static File saves(Context c, String game) { return dir(new File(work(c), "saves/" + game)); }
    static File log(Context c, boolean replay) {
        File ext = c.getExternalFilesDir("logs");
        return new File(ext != null ? dir(ext) : dir(new File(work(c), "logs")), replay ? "last-replay.log" : "last-run.log");
    }
    static File pgoDir(Context c) {
        File ext = c.getExternalFilesDir("pgo");
        return ext != null ? dir(ext) : dir(new File(work(c), "pgo"));
    }

    static boolean validSession(String name) {
        return name != null && name.matches("GYFEA4-[0-9]{8}-[0-9]{6}(-[0-9]{3})?[.]krec");
    }

    static File dir(File f) { f.mkdirs(); return f; }
}
