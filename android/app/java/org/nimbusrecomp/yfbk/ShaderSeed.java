// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Keep the packaged Aurora input separate from the writable device pipeline cache. */
final class ShaderSeed {
    private ShaderSeed() { }
    static final String NAME = "initial_pipeline_cache.db";
    interface Asset { InputStream open() throws IOException; }

    static File prepare(File base, String sha, Asset asset) throws IOException {
        if (sha.isEmpty()) return null;
        if (!sha.matches("[0-9a-f]{64}")) throw new IOException("Bad shader seed fingerprint");
        File dir = new File(base, "sbk-shaders");
        Files.createDirectories(dir.toPath());
        File dst = new File(dir, NAME);
        if (dst.isFile()) {
            try (InputStream current = Files.newInputStream(dst.toPath())) {
                if (sha.equals(digest(current, null))) return dir;
            }
        }
        File tmp = File.createTempFile("seed-", ".part", dir);
        try {
            try (InputStream src = asset.open(); OutputStream out = Files.newOutputStream(tmp.toPath())) {
                if (!sha.equals(digest(src, out))) throw new IOException("Incomplete shader seed");
            }
            Files.move(tmp.toPath(), dst.toPath(), StandardCopyOption.REPLACE_EXISTING,
                       StandardCopyOption.ATOMIC_MOVE);
            return dir;
        } finally {
            tmp.delete();
        }
    }

    private static String digest(InputStream in, OutputStream dest) throws IOException {
        MessageDigest hash;
        try { hash = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException impossible) { throw new AssertionError(impossible); }
        byte[] data = new byte[64 * 1024];
        for (int n; (n = in.read(data)) != -1;) {
            hash.update(data, 0, n);
            if (dest != null) dest.write(data, 0, n);
        }
        StringBuilder hex = new StringBuilder(64);
        for (byte b : hash.digest()) {
            hex.append(Character.forDigit((b & 255) >>> 4, 16));
            hex.append(Character.forDigit(b & 15, 16));
        }
        return hex.toString();
    }
}
