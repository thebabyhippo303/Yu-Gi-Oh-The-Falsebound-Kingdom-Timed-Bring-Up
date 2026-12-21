// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;

/** Installation checks for the read-only input to Aurora's existing cache merger. */
public final class ShaderSeedTest {
    static String hash(byte[] bytes) throws Exception {
        StringBuilder s = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(bytes)) s.append(String.format("%02x", b));
        return s.toString();
    }
    static void same(Path file, byte[] data) throws IOException {
        if (!Arrays.equals(Files.readAllBytes(file),data)) throw new AssertionError("Unexpected seed contents");
    }
    public static void main(String[] args) throws Exception {
        File dir = Files.createTempDirectory("test-yfbk-cache").toFile();
        ShaderSeed.Asset unused = () -> { throw new AssertionError("unexpected asset read"); };
        if (ShaderSeed.prepare(dir,"",unused) != null) throw new AssertionError("Unseeded build");
        byte[] a = {1,2,3}, b = {4,5}, sentinel = {9,8,7};
        Path writable = dir.toPath().resolve("pipeline_cache.db");
        Files.write(writable,sentinel);
        File first = ShaderSeed.prepare(dir,hash(a),() -> new ByteArrayInputStream(a));
        Path file = first.toPath().resolve(ShaderSeed.NAME);
        same(file,a);
        if (!first.equals(ShaderSeed.prepare(dir,hash(a),unused))) throw new AssertionError("Warm path");
        try {
            ShaderSeed.prepare(dir,hash(b),() -> new ByteArrayInputStream(new byte[]{4}));
            throw new AssertionError("Truncated archive entry accepted");
        } catch(IOException expected) {
            same(file,a);
            if (first.list().length != 1) throw new AssertionError("Partial seed left behind");
        }
        ShaderSeed.prepare(dir,hash(b),() -> new ByteArrayInputStream(b));
        same(file,b);
        Files.write(file,new byte[]{0});
        ShaderSeed.prepare(dir,hash(b),() -> new ByteArrayInputStream(b));
        same(file,b);
        same(writable,sentinel);
        Files.delete(file);
        Files.delete(first.toPath());
        Files.delete(writable);
        Files.delete(dir.toPath());
    }
}
