// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;

/** The launcher and desktop must hash the same bytes, even across multiple reads. */
public final class DiscTest {
    private static final int OFFSET = 0x2000, LENGTH = 0x12001;
    private final Path disc;
    private final String[] known;

    private DiscTest(Path file, byte[] data) throws Exception {
        disc = file;
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(Arrays.copyOfRange(data, OFFSET, OFFSET + LENGTH));
        StringBuilder row = new StringBuilder("DEMO00=");
        for (byte b : hash) row.append(String.format("%02x", b));
        known = new String[] {row.toString()};
    }

    private void check(String what, byte[] data, boolean valid) throws IOException {
        Files.write(disc, data);
        try (FileChannel in = FileChannel.open(disc)) {
            String id = Disc.check(in, known);
            if (!valid || !id.equals("DEMO00")) throw new AssertionError(what);
        } catch (Disc.Invalid | java.io.EOFException e) {
            if (valid) throw new AssertionError(what, e);
        }
    }

    public static void main(String[] args) throws Exception {
        ByteBuffer image = ByteBuffer.allocate(OFFSET + LENGTH + 32);
        image.put("DEMO00".getBytes(StandardCharsets.US_ASCII));
        image.putInt(0x1c, 0xc2339f3d).putInt(0x420, OFFSET);
        // Last data section ends one byte beyond a full block. Ignore a zero-sized section.
        image.putInt(OFFSET, -1);
        image.putInt(OFFSET + 17 * 4, 0x100);
        image.putInt(OFFSET + 0x90 + 17 * 4, LENGTH - 0x100);
        byte[] bytes = image.array();
        Path file = Files.createTempFile("disc-check", ".bin");
        try {
            DiscTest t = new DiscTest(file, bytes);
            t.check("valid", bytes, true);
            bytes[OFFSET + LENGTH]++;
            t.check("outside DOL", bytes, true);
            t.check("truncated header", Arrays.copyOf(bytes, 0x20), false);
            t.check("truncated section", Arrays.copyOf(bytes, OFFSET + LENGTH - 1), false);
            for (int off : new int[] {0, 0x1c, 0x420, OFFSET + LENGTH - 1}) {
                byte[] bad = bytes.clone();
                bad[off] ^= 1;
                t.check("changed byte " + off, bad, false);
            }
            image.putInt(OFFSET + 0x90, -1);
            t.check("out of range", bytes, false);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
