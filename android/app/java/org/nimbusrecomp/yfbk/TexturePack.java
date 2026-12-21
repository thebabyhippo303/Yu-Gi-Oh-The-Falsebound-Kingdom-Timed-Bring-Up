// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.BufferedInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** A private, unpublished directory until the entire selection has been verified.
 * Only renderer keys and tier names become paths. An archive cannot supply a destination.
 */
final class TexturePack implements AutoCloseable {
    private static final Pattern KEY = Pattern.compile(
            "tex1_[0-9]+x[0-9]+(?:_m)?_[a-f0-9]{16}(?:_[a-f0-9]{16})?_[0-9]+\\.(png|dds)");
    private static final Pattern TIER = Pattern.compile("(?:[1-9]|1[0-6])x");
    private static final long RESERVE = 64L << 20;
    private static final long MAX_TEXTURE_BYTES = 256L << 20;
    private static final int MAX_MANIFEST_BYTES = 4 << 20;
    private final byte[] block = new byte[65536];
    private final Set<String> names = new HashSet<>();
    private final File root;
    private final String game;
    private final ReadGame readGame;
    private final Progress progress;
    private long space;
    private int entries;
    private boolean kept;

    interface Source { InputStream open() throws IOException; }
    interface ReadGame { String from(String json) throws IOException; }
    interface Progress { void update(int count); }
    static final class Invalid extends IOException {
        Invalid(String reason) { super(reason); }
    }

    TexturePack(File parent, String game, ReadGame readGame, Progress progress) throws IOException {
        root = Files.createTempDirectory(parent.toPath(), "pack-").toFile();
        this.game = game;
        this.readGame = readGame;
        this.progress = progress;
        space = root.getUsableSpace() - RESERVE;
    }

    void read(ZipFile zip) throws IOException {
        Enumeration<? extends ZipEntry> items = zip.entries();
        while (items.hasMoreElements()) {
            ZipEntry e = items.nextElement();
            if (!e.isDirectory()) add(e.getName(), e.getSize(), e.getCrc(), () -> zip.getInputStream(e));
        }
    }

    void add(String path, long expected, long crc, Source source) throws IOException {
        if (++entries > 100000 || path.length() > 2048) throw new Invalid("Too many entries or an invalid path.");
        String[] parts = path.replace('\\', '/').split("/", -1);
        String tier = "";
        for (String part : parts) {
            if (part.isEmpty() || part.equals(".") || part.equals("..") || part.indexOf('\0') >= 0 ||
                    part.indexOf(':') >= 0) throw new Invalid("The pack contains an invalid path.");
            if (part.equals("__MACOSX")) return;
            String s = part.toLowerCase(Locale.ROOT);
            if (TIER.matcher(s).matches()) tier = s;
            else if (s.equals("2x-lite") || s.equals("4x-lite")) tier = s.substring(0, 2);
        }
        String file = parts[parts.length - 1].toLowerCase(Locale.ROOT);
        if (file.equals("manifest.json")) {
            if (expected > MAX_MANIFEST_BYTES) throw new Invalid("Texture pack manifest is too large.");
            try (InputStream in = source.open()) {
                if (in == null) throw new IOException();
                java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
                for (int n; (n = in.read(block)) != -1;) {
                    if (bytes.size() + n > MAX_MANIFEST_BYTES) throw new Invalid("Texture pack manifest is too large.");
                    bytes.write(block, 0, n);
                }
                byte[] raw = bytes.toByteArray();
                CRC32 sum = new CRC32();
                sum.update(raw);
                verify(expected, raw.length, crc, sum);
                String found = readGame.from(new String(raw, StandardCharsets.UTF_8));
                if (!found.isEmpty() && !found.equals(game))
                    throw new Invalid("That pack is for " + found + ". Choose the pack for " + game + ".");
            }
            return;
        }
        if (!KEY.matcher(file).matches()) return;
        if (expected > MAX_TEXTURE_BYTES || file.length() > 160) throw new Invalid("Invalid texture dimensions or size.");
        if (expected > space) throw new Invalid("Free some space to import this texture pack.");
        File dir = tier.isEmpty() ? root : new File(root, tier);
        if (!dir.isDirectory() && !dir.mkdir() && !dir.isDirectory()) throw new IOException();
        if (!names.add(tier + "/" + file.substring(0, file.length() - 4)))
            throw new Invalid("The same texture appears twice in one tier. Choose just one pack.");
        long copied = 0;
        CRC32 sum = new CRC32();
        try (InputStream raw = source.open()) {
            if (raw == null) throw new IOException();
            BufferedInputStream in = new BufferedInputStream(raw, 8192);
            in.mark(160);
            byte[] head = new byte[148];
            int used = 0;
            while (used < head.length) {
                int n = in.read(head, used, head.length - used);
                if (n <= 0) break;
                used += n;
            }
            checkHeader(head, used, file.endsWith(".dds"));
            in.reset();
            try (OutputStream out = Files.newOutputStream(new File(dir, file).toPath(), StandardOpenOption.CREATE_NEW)) {
                for (int n; (n = in.read(block)) != -1;) {
                    if ((space -= n) < 0) throw new Invalid("Free some space to import this texture pack.");
                    if ((copied += n) > MAX_TEXTURE_BYTES) throw new Invalid("Texture file is too large.");
                    sum.update(block, 0, n);
                    out.write(block, 0, n);
                }
            }
        }
        verify(expected, copied, crc, sum);
        if (names.size() % 128 == 0) progress.update(names.size());
    }

    private static void verify(long expected, long copied, long crc, CRC32 sum) throws Invalid {
        if ((expected >= 0 && expected != copied) || (crc >= 0 && crc != sum.getValue()))
            throw new Invalid("An entry is incomplete or damaged. Choose a complete pack.");
    }

    private static void checkHeader(byte[] head, int length, boolean dds) throws Invalid {
        java.nio.ByteBuffer b = java.nio.ByteBuffer.wrap(head);
        if (!dds) {
            if (length < 33 || b.getLong(0) != 0x89504e470d0a1a0aL || b.getInt(12) != 0x49484452)
                throw new Invalid("An image is not a complete PNG.");
            return;
        }
        if (length < 128 || b.getInt(0) != 0x44445320) throw new Invalid("Invalid DDS texture.");
        if (b.getInt(84) == 0x44583130) {
            if (length < 148) throw new Invalid("Truncated DDS texture.");
            int format = b.order(java.nio.ByteOrder.LITTLE_ENDIAN).getInt(128);
            if (format == 71 || format == 77 || format == 83 || format == 98 || format == 99)
                throw new Invalid("This is a PC texture pack. Choose the Android ASTC or PNG pack.");
        }
    }

    int count() { return names.size(); }

    File checkedDirectory() throws Invalid {
        if (names.isEmpty()) throw new Invalid("No GameCube textures found. Choose the ZIP or its texture folder.");
        return root;
    }

    void keep() { kept = true; }

    static void discard(File dir) {
        if (dir == null || !dir.getName().matches("pack-[0-9]+")) return;
        deleteContents(dir);
    }

    private static void deleteContents(File f) {
        if (!Files.isSymbolicLink(f.toPath()) && f.isDirectory()) {
            File[] children = f.listFiles();
            if (children != null) for (File child : children) deleteContents(child);
        }
        f.delete();
    }

    @Override public void close() {
        if (!kept) discard(root);
    }
}
