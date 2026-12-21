// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

/** Link a game disc. DIY builds also accept a locally built arm64 core. */
public class LauncherActivity extends Activity {
    static final String GAME_ID = "GYFEA4";
    static final String TITLE = "Yu-Gi-Oh! The Falsebound Kingdom";
    static final int BG = 0xFF10131C, CARD = 0xFF1A1F2C, TEXT = 0xFFE8ECF4, SUB = 0xFF9AA4B8, ACCENT = 0xFFF5A623,
            GOOD = 0xFF57D38C, BAD = 0xFFFF7A6B;
    static final int PICK_DISC = 1, PICK_CORE = 2, PICK_PACK = 3, PICK_TREE = 4;

    SharedPreferences prefs;
    TextView discRow, coreRow, rendererRow, packRow, note;
    boolean replaying, resumed;
    Runnable pendingLaunch;
    Button play, replay, chooseDisc, chooseCore, packButton;
    boolean busy;
    boolean started;   // a game was started from here: the note says how it ended

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("launcher", MODE_PRIVATE);
        LinearLayout root = column(24);
        root.setBackgroundColor(BG);

        LinearLayout head = card();
        LinearLayout titles = column(0);
        titles.addView(text(TITLE, 22, TEXT, true));
        titles.addView(text("GameCube   /   Native Port   /   Eye of Providence", 14, SUB, false));
        head.addView(titles, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        LinearLayout plays = column(0);
        play = button("▶  PLAY", v -> start(null, 0));
        play.setTextSize(20);
        play.setPadding(40, 16, 40, 16);
        plays.addView(play);
        if (Paths.recordSessions(this)) {
            titles.addView(text("Training recording starts with PLAY", 14, ACCENT, true));
            replay = button("REPLAY…", v -> chooseSession());
            plays.addView(replay);
        }
        head.addView(plays);
        root.addView(head);

        LinearLayout setup = card();
        setup.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout details = column(0);
        details.addView(text(Paths.bundled(this) ? "GAME FILES" : "SETUP", 13, SUB, true));
        discRow = text("", 16, TEXT, false);
        coreRow = text("", 16, TEXT, false);
        rendererRow = text("", 16, TEXT, false);
        details.addView(discRow);
        details.addView(coreRow);
        details.addView(rendererRow);
        packRow = text("", 15, SUB, false);
        details.addView(packRow);
        setup.addView(details, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        LinearLayout picks = column(0);
        chooseDisc = button("Choose disc…", v -> pick(PICK_DISC));
        picks.addView(chooseDisc);
        if (!Paths.bundled(this)) {
            chooseCore = button("Choose core…", v -> pick(PICK_CORE));
            picks.addView(chooseCore);
        }
        packButton = button("HD textures…", v -> choosePack());
        picks.addView(packButton);
        setup.addView(picks);
        note = text("The menu button or F1 opens Eye of Providence.", 14, SUB, false);
        root.addView(note);
        root.addView(setup);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        scroll.addView(root);
        setContentView(scroll);
        refresh();
        if (play.isEnabled()) play.requestFocus();
        else chooseDisc.requestFocus();
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        if (started) {
            started = false;
            if (Paths.recordSessions(this) && !replaying) {
                try {
                    File cacheDb = new File(Paths.work(this), "eop/cache/pipeline_cache.db");
                    if (cacheDb.isFile()) {
                        Files.copy(cacheDb.toPath(), new File(Paths.pgoDir(this), "pipeline_cache.db").toPath(),
                                StandardCopyOption.REPLACE_EXISTING);
                    }
                } catch (Exception ignored) { }
            }
            String result = howItEnded();
            note.setText(result);
            if (!"Game closed.".equals(result) && !result.startsWith("Replay complete")) {
                new android.app.AlertDialog.Builder(this).setTitle("Session stopped")
                        .setMessage(result).setPositiveButton(android.R.string.ok, null).show();
            }
        }
        refresh();
    }

    @Override protected void onPause() {
        resumed = false;
        pendingLaunch = null;
        super.onPause();
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) launchWhenReady();
    }

    // Disc verification can finish before the session chooser gives focus back.
    // Consume the requested launch once, and never start it from the background.
    void launchWhenReady() {
        if (pendingLaunch == null || !resumed || !hasWindowFocus()) return;
        Runnable launch = pendingLaunch;
        pendingLaunch = null;
        launch.run();
    }

    String game() { return GAME_ID; }

    void refresh() {
        chooseDisc.setEnabled(!busy);
        packButton.setEnabled(!busy);
        boolean packed = linkedPack(game()) != null;
        packRow.setText(packed ? "✓ HD textures  ·  " + prefs.getInt("textureCount." + game(), 0) + " imported"
                : "Optional  ·  Android texture ZIP or folder");
        packRow.setTextColor(packed ? GOOD : SUB);
        if (chooseCore != null) chooseCore.setEnabled(!busy);
        String disc = prefs.getString("disc." + game(), null);
        String discId = disc != null ? prefs.getString("discid." + game(), "") : "";
        boolean discOk = disc != null && game().equals(discId);
        discRow.setText(discOk ? "✓ " + TITLE + "  ·  " + discId :
                "Choose your USA disc for " + TITLE + " (ISO, GCM or NKit ISO).");
        discRow.setTextColor(discOk ? GOOD : TEXT);
        File core = Paths.core(this, game());
        boolean coreOk = core.isFile();
        if (Paths.bundled(this)) {
            coreRow.setVisibility(coreOk ? View.GONE : View.VISIBLE);
            coreRow.setText(coreOk ? "" : "Package incomplete. Reinstall the app.");
        } else {
            coreRow.setVisibility(View.VISIBLE);
            coreRow.setText(coreOk ? "✓ Imported core  ·  " + (core.length() >> 20) + " MiB"
                    : "Choose your Android arm64 core (.so) for " + TITLE + ".");
        }
        coreRow.setTextColor(coreOk ? GOOD : BAD);
        rendererRow.setText("✓ Renderer: Eye of Providence " + getString(R.string.eop_version) + " (included)");
        rendererRow.setTextColor(GOOD);
        boolean ready = discOk && coreOk && !busy;
        play.setEnabled(ready);
        if (replay != null) replay.setEnabled(ready);
        style(play, ready);
    }

    void pick(int what) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        startActivityForResult(i, what);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (busy || !"content".equals(uri.getScheme())) return;
        if (request == PICK_DISC) {
            checkDisc(uri, true, null);
        } else if (request == PICK_PACK || request == PICK_TREE) {
            importPack(uri, request == PICK_TREE);
        } else if (request == PICK_CORE && !Paths.bundled(this)) {
            copyCore(uri);
        }
    }

    private File packParent(String id) {
        File dir = Paths.dir(new File(Paths.work(this), "textures/" + id));
        try { new File(dir, ".nomedia").createNewFile(); } catch (Exception ignored) { }
        return dir;
    }

    private File linkedPack(String id) {
        String name = prefs.getString("pack." + id, "");
        if (!name.matches("pack-[0-9]+")) return null;
        File folder = new File(packParent(id), name);
        return folder.isDirectory() ? folder : null;
    }

    private void choosePack() {
        if (busy) return;
        String id = game();
        String[] choices = linkedPack(id) == null
                ? new String[]{"Choose a ZIP…", "Choose a folder…"}
                : new String[]{"Replace with a ZIP…", "Replace with a folder…", "Remove pack from this game"};
        new android.app.AlertDialog.Builder(this)
                .setTitle("HD textures  ·  " + TITLE)
                .setItems(choices, (dialog, which) -> {
                    if (which == 0) pick(PICK_PACK);
                    else if (which == 1) startActivityForResult(
                            new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), PICK_TREE);
                    else removePack(id);
                })
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void removePack(String id) {
        File previous = linkedPack(id);
        if (previous == null) return;
        new android.app.AlertDialog.Builder(this)
                .setTitle("Remove the imported textures?")
                .setMessage("Your original files and saved games will stay where they are.")
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Remove", (dialog, which) -> {
                    begin("Removing HD textures…");
                    new Thread(() -> {
                        boolean removed = prefs.edit().remove("pack." + id).remove("textureCount." + id).commit();
                        if (removed) TexturePack.discard(previous);
                        runOnUiThread(() -> { if (!isDestroyed()) finishCheck(removed
                                ? "Using the original textures." : "Could not update the texture link."); });
                    }, "remove-pack").start();
                }).show();
    }

    private void importPack(Uri uri, boolean tree) {
        final String id = game(), title = TITLE;
        final File previous = linkedPack(id);
        begin("Checking HD textures for " + title + "…");
        new Thread(() -> {
            String message;
            try (TexturePack pack = new TexturePack(packParent(id), id, PackDocuments::gameId, count -> {
                if (isDestroyed() || isFinishing()) throw new java.util.concurrent.CancellationException();
                runOnUiThread(() -> {
                    if (!isDestroyed()) note.setText("Importing HD textures for " + title + "  ·  " + count);
                });
            })) {
                if (tree) PackDocuments.readTree(getContentResolver(), uri, pack);
                else PackDocuments.readZip(getContentResolver(), uri, pack, getCacheDir());
                File root = pack.checkedDirectory();
                if (isDestroyed() || isFinishing()) return;
                // Publish only the fully checked import. The old link stays usable during extraction.
                if (!prefs.edit().putString("pack." + id, root.getName())
                        .putInt("textureCount." + id, pack.count()).commit()) throw new java.io.IOException();
                pack.keep();
                TexturePack.discard(previous);
                message = "Imported " + pack.count() + " textures for " + title + ".";
            } catch (TexturePack.Invalid e) {
                message = e.getMessage();
            } catch (java.util.zip.ZipException e) {
                message = "Choose a complete Android texture ZIP or an extracted folder.";
            } catch (Exception e) {
                message = "Cannot read the pack. Check the selection and available storage.";
            }
            final String status = message;
            runOnUiThread(() -> { if (!isDestroyed()) finishCheck(status); });
        }, "import-textures").start();
    }

    void begin(String message) {
        busy = true;
        note.setText(message);
        refresh();
    }

    void finishCheck(String message) {
        busy = false;
        note.setText(message);
        refresh();
    }

    /** Verify new links and old links from earlier app versions before a game uses them. */
    void checkDisc(Uri uri, boolean link, Runnable after) {
        final String selected = game();
        final String[] known = getResources().getStringArray(R.array.disc_digests);
        begin("Checking the disc…");
        new Thread(() -> {
            String id;
            try {
                ParcelFileDescriptor fd = getContentResolver().openFileDescriptor(uri, "r");
                if (fd == null) throw new java.io.IOException();
                try (ParcelFileDescriptor.AutoCloseInputStream in = new ParcelFileDescriptor.AutoCloseInputStream(fd)) {
                    id = Disc.check(in.getChannel(), known);
                }
                if (!link && !id.equals(selected)) throw new Disc.Invalid("This disc changed. Choose it again.");
                if (link) getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
            } catch (Exception e) {
                final String reason = e instanceof Disc.Invalid
                        ? e.getMessage() : "Unable to read the disc. Choose a local ISO, GCM or NKit ISO.";
                runOnUiThread(() -> { if (!isDestroyed()) finishCheck(reason); });
                return;
            }
            final String checked = id;
            runOnUiThread(() -> {
                if (isDestroyed() || isFinishing()) return;
                if (link) {
                    prefs.edit().putString("game", checked).putString("disc." + checked, uri.toString())
                            .putString("discid." + checked, checked).apply();
                }
                finishCheck(TITLE + " disc verified.");
                if (after != null && resumed && checked.equals(game())) {
                    pendingLaunch = after;
                    launchWhenReady();
                }
            });
        }, "check-disc").start();
    }

    /** Stage beside the old file. A bad selection or failed copy leaves that file intact. */
    void copyCore(Uri uri) {
        final File to = Paths.core(this, game());
        final String title = TITLE;
        begin("Copying the core…");
        new Thread(() -> {
            File temp = null;
            String message;
            try {
                temp = File.createTempFile("import-", ".so", to.getParentFile());
                try (InputStream in = getContentResolver().openInputStream(uri);
                     OutputStream out = new FileOutputStream(temp)) {
                    if (in == null) throw new java.io.IOException();
                    byte[] buf = new byte[1 << 20];
                    int n;
                    while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                }
                if (isArm64Elf(temp)) {
                    Files.move(temp.toPath(), to.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
                    message = title + " core imported.";
                } else message = "Choose an Android arm64 shared library (.so).";
            } catch (Exception e) {
                message = "The core could not be imported. Check the file and available storage.";
            } finally {
                if (temp != null) temp.delete();
            }
            final String result = message;
            runOnUiThread(() -> { if (!isDestroyed()) finishCheck(result); });
        }, "import-core").start();
    }

    static boolean isArm64Elf(File f) {
        try (InputStream in = new java.io.FileInputStream(f)) {
            byte[] h = new byte[20];
            return in.read(h) == 20 && h[0] == 0x7F && h[1] == 'E' && h[2] == 'L' && h[3] == 'F' && h[4] == 2 && h[5] == 1
                && h[16] == 3 && h[17] == 0 && h[18] == (byte) 0xB7 && h[19] == 0;
        } catch (Exception e) {
            return false;
        }
    }

    /** Private recorder builds use the same deterministic session player as the native host. */
    void chooseSession() {
        if (busy || !Paths.recordSessions(this)) return;
        String[] names = Paths.pgoDir(this).list((dir, name) ->
                Paths.validSession(name) && new File(dir, name).isFile());
        if (names == null || names.length == 0) {
            note.setText("Start a run with PLAY to record a session first.");
            return;
        }
        java.util.Arrays.sort(names, java.util.Collections.reverseOrder());
        new android.app.AlertDialog.Builder(this).setTitle("Recorded sessions · UTC")
                .setItems(names, (dialog, index) -> new android.app.AlertDialog.Builder(this)
                        .setTitle("Replay using the recorded memory card")
                        .setItems(new String[]{"Normal speed", "Uncapped", "Trace display copies"},
                                (choice, mode) -> start(names[index], mode))
                        .setNegativeButton(android.R.string.cancel, null).show())
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    void start(String session, int mode) {
        if (busy || !play.isEnabled()) return;
        String g = game();
        String disc = prefs.getString("disc." + g, "");
        Intent i = new Intent(this, GameActivity.class);
        i.putExtra("game", g);
        i.putExtra("title", TITLE);
        if (session != null) {
            if (!Paths.recordSessions(this) || !Paths.validSession(session)
                    || !new File(Paths.pgoDir(this), session).isFile()) {
                note.setText("This recording is unavailable.");
                return;
            }
            i.putExtra("replaySession", session);
            i.putExtra("replayMode", mode);
        } else if (Paths.recordSessions(this)) {
            i.putExtra("recordSession", true);
        }
        i.putExtra("disc", disc);
        File linked = linkedPack(g);
        if (linked != null) i.putExtra("texturePack", linked.getPath());
        checkDisc(Uri.parse(disc), false, () -> launch(i));
    }

    void launch(Intent i) {
        replaying = i.hasExtra("replaySession");
        Paths.log(this, replaying).delete();
        writePerformanceRows();
        started = true;
        note.setText((replaying ? "Replaying " : "Playing ") + TITLE + "…");
        startActivity(i);
    }

    /** The performance overlay is on by default, as on the desktop (Eye of Providence's own settings file). */
    void writePerformanceRows() {
        File perf = new File(Paths.dir(new File(Paths.work(this), "eop/user")), "performance.ini");
        if (perf.isFile()) return;
        try (OutputStream out = new FileOutputStream(perf)) {
            out.write("fps=1\nspeed=1\nmaximum=1\nload=1\nframetime=1\nvi=1\nresolution=1\n".getBytes(StandardCharsets.US_ASCII));
        } catch (Exception ignored) { }
    }

    /** How the last game ended, from its log: a loud stop, or "Game closed." */
    String howItEnded() {
        // Keep a long play session from loading the entire log into the launcher's UI thread.
        try (RandomAccessFile log = new RandomAccessFile(Paths.log(this, replaying), "r")) {
            long size = log.length();
            byte[] tail = new byte[(int) Math.min(size, 65536)];
            log.seek(size - tail.length);
            log.readFully(tail);
            String[] lines = new String(tail, StandardCharsets.UTF_8).split("\\r?\\n");
            if (replaying) {
                final String prefix = "kami-gc: session replay complete ";
                for (int i = lines.length - 1; i >= 0; --i) {
                    if (lines[i].startsWith(prefix)) return "Replay complete " + lines[i].substring(prefix.length());
                }
            }
            for (int i = lines.length - 1; i >= 0; --i) {
                String l = lines[i];
                if (l.startsWith("crash: ")) return "The game stopped: " + l.substring(7);
                if (l.startsWith("kami-gc: stopped after")) return "Game closed.";
                if (l.startsWith("kami-gc: ") && !l.contains("JAudio") && !l.contains("EFB peeks"))
                    return "The game stopped: " + l.substring("kami-gc: ".length());
            }
        } catch (Exception ignored) { }
        return "Game closed.";
    }

    // --- looks
    LinearLayout column(int pad) { LinearLayout l = new LinearLayout(this); l.setOrientation(LinearLayout.VERTICAL); l.setPadding(pad, pad, pad, pad); return l; }
    LinearLayout row() { LinearLayout l = new LinearLayout(this); l.setOrientation(LinearLayout.HORIZONTAL); return l; }
    LinearLayout card() {
        LinearLayout l = row();
        l.setPadding(28, 24, 28, 24);
        GradientDrawable g = new GradientDrawable(); g.setColor(CARD); g.setCornerRadius(24);
        l.setBackground(g);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 24);
        l.setLayoutParams(lp);
        return l;
    }
    TextView text(String s, int sp, int color, boolean bold) {
        TextView t = new TextView(this); t.setText(s); t.setTextSize(sp); t.setTextColor(color); t.setPadding(0, 6, 0, 6);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }
    Button button(String s, View.OnClickListener l) {
        Button b = new Button(this); b.setText(s); b.setAllCaps(false); b.setOnClickListener(l); b.setFocusable(true);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 8, 12, 8);
        b.setLayoutParams(lp);
        style(b, false);
        return b;
    }
    void style(Button b, boolean on) {
        GradientDrawable g = new GradientDrawable(); g.setCornerRadius(16);
        g.setColor(on ? ACCENT : CARD);
        g.setStroke(b.hasFocus() ? 6 : 3, b.hasFocus() ? Color.WHITE : (on ? ACCENT : 0xFF3A4256));
        b.setBackground(g);
        b.setTextColor(on ? 0xFF1A1205 : (b.isEnabled() ? TEXT : SUB));
        b.setOnFocusChangeListener((v, has) -> { GradientDrawable d = (GradientDrawable) v.getBackground(); d.setStroke(has ? 6 : 3, has ? Color.WHITE : (on ? ACCENT : 0xFF3A4256)); });
    }
}
