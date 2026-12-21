// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Same disc and main.dol check as scripts/fbkdisc.py, on a seekable document. */
final class Disc {
    private Disc() { }

    /** Safe to show in the launcher, unlike errors from a document provider. */
    static final class Invalid extends IllegalArgumentException {
        Invalid(String reason) { super(reason); }
    }

    private static ByteBuffer read(FileChannel file, long offset, ByteBuffer bytes, int length) throws IOException {
        bytes.clear();
        bytes.limit(length);
        while (bytes.hasRemaining()) {
            if (file.read(bytes, offset + bytes.position()) <= 0) throw new EOFException();
        }
        bytes.flip();
        return bytes;
    }

    static String check(FileChannel file, String[] known) throws IOException {
        ByteBuffer buf = ByteBuffer.allocate(64 * 1024);
        read(file, 0, buf, 0x440);
        if (buf.getInt(0x1c) != 0xc2339f3d)
            throw new Invalid("Choose a GameCube ISO, GCM or NKit ISO.");
        String id = new String(buf.array(), 0, 6, StandardCharsets.US_ASCII);
        String expected = null;
        for (String row : known) if (row.startsWith(id + "=")) expected = row.substring(7);
        if (expected == null)
            throw new Invalid("Choose a USA disc for Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4).");

        long dol = Integer.toUnsignedLong(buf.getInt(0x420));
        read(file, dol, buf, 0x100);
        long length = 0x100;
        for (int i = 0; i < 18; ++i) {
            long size = Integer.toUnsignedLong(buf.getInt(0x90 + i * 4));
            if (size != 0) length = Math.max(length, Integer.toUnsignedLong(buf.getInt(i * 4)) + size);
        }
        if (dol < 0x440 || length > 64L * 1024 * 1024 || dol + length > file.size())
            throw new Invalid("The disc appears incomplete. Check your dump.");
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError(impossible);
        }
        for (long pos = 0; pos < length; pos += buf.capacity()) {
            digest.update(read(file, dol + pos, buf, (int) Math.min(buf.capacity(), length - pos)));
        }
        StringBuilder actual = new StringBuilder(64);
        for (byte b : digest.digest()) {
            actual.append(Character.forDigit((b & 255) >>> 4, 16));
            actual.append(Character.forDigit(b & 15, 16));
        }
        if (!expected.contentEquals(actual))
            throw new Invalid(id + " has a different main.dol. Check the disc revision.");
        return id;
    }
}
