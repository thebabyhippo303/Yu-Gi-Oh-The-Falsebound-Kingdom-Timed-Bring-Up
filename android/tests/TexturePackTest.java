// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/** Storage and validation checks without any game data or network access. */
public final class TexturePackTest {
    private static final String KEY = "tex1_32x32_aabbccdd00112233_4";
    interface Check { void run(TexturePack pack) throws IOException; }

    private static void add(TexturePack pack, String path, byte[] data) throws IOException {
        pack.add(path, data.length, -1, () -> new ByteArrayInputStream(data));
    }
    private static TexturePack importer(File dir) throws IOException {
        // Test manifests are just the game ID. The Android picker uses the platform JSON parser.
        return new TexturePack(dir, "DEMO00", text -> text, count -> {});
    }
    private static void reject(File dir, String reason, Check action) throws IOException {
        try (TexturePack pack = importer(dir)) {
            action.run(pack);
            pack.checkedDirectory();
            throw new AssertionError("Accepted " + reason);
        } catch (TexturePack.Invalid ok) {
            if (dir.list().length != 0) throw new AssertionError("Partial import after " + reason);
        }
    }
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("test-textures-");
        File dir = root.toFile();
        java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
        javax.imageio.ImageIO.write(new java.awt.image.BufferedImage(32, 32,
                java.awt.image.BufferedImage.TYPE_INT_ARGB), "png", buf);
        byte[] png = buf.toByteArray();
        byte[] dds = ByteBuffer.allocate(164).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                .putInt(0, 0x20534444).putInt(4,124).putInt(12,4).putInt(16,4)
                .putInt(84,0x30315844).putInt(128,134).array();
        reject(dir, "empty selection", t -> add(t, "README.txt", png));
        reject(dir, "parent", t -> add(t, "../" + KEY + ".png", png));
        reject(dir, "backslash parent", t -> add(t, "root\\..\\" + KEY + ".png", png));
        reject(dir, "absolute path", t -> add(t, "/2x/" + KEY + ".png", png));
        reject(dir, "short header", t -> add(t, KEY + ".dds", Arrays.copyOf(dds, 64)));
        reject(dir, "corrupt checksum", t -> t.add(KEY+".png", png.length, 123, () -> new ByteArrayInputStream(png)));
        reject(dir, "wrong disc after valid data", t -> {
            add(t, "pack/2x/" + KEY + ".dds", dds);
            add(t, "pack/manifest.json", "DEMO01".getBytes());
        });
        reject(dir, "duplicate key", t -> {
            add(t, "prefix/2x/" + KEY + ".png", png);
            add(t, "2x/" + KEY + ".dds", dds);
        });
        reject(dir, "PC texture", t -> {
            byte[] pc = dds.clone(); pc[128] = 98;
            add(t, KEY + ".dds", pc);
        });
        Path zip = root.resolve("pack.zip");
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(zip))) {
            for (String name : new String[]{"root/2x/" + KEY + ".png", "root/4x/" + KEY + ".dds",
                    "root/manifest.json", "unrelated.txt"}) {
                out.putNextEntry(new ZipEntry(name));
                out.write(name.endsWith(".png") ? png : name.endsWith(".dds") ? dds : "DEMO00".getBytes());
                out.closeEntry();
            }
        }
        try (TexturePack t = importer(dir); ZipFile input = new ZipFile(zip.toFile())) {
            t.read(input);
            Path extracted = t.checkedDirectory().toPath();
            if (t.count() != 2 || Files.exists(extracted.resolve("unrelated.txt")) ||
                    !Arrays.equals(png, Files.readAllBytes(extracted.resolve("2x/" + KEY + ".png"))) ||
                    !Arrays.equals(dds, Files.readAllBytes(extracted.resolve("4x/" + KEY + ".dds"))))
                throw new AssertionError("Wrong extracted data");
        }
        Files.delete(zip);
        Files.delete(root);
    }
}
