// SPDX-License-Identifier: GPL-3.0-only
package org.nimbusrecomp.yfbk;

import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipFile;

/** Read only the document or tree granted by the system picker. */
final class PackDocuments {
    private PackDocuments() { }

    static String gameId(String text) throws TexturePack.Invalid {
        try {
            JSONObject object = new JSONObject(text);
            for (String key : new String[]{"game", "game_id", "gameId", "id"}) {
                String value = object.optString(key, "").trim().toUpperCase(Locale.ROOT);
                if (value.matches("[A-Z0-9]{6}")) return value;
            }
            return "";
        } catch (JSONException e) {
            throw new TexturePack.Invalid("Invalid texture pack manifest.");
        }
    }

    static void readZip(ContentResolver resolver, Uri uri, TexturePack pack, File cache) throws IOException {
        // A seekable local document needs no second copy of a multi-gigabyte archive.
        ZipFile opened = null;
        try (ParcelFileDescriptor fd = resolver.openFileDescriptor(uri, "r")) {
            if (fd != null && fd.getStatSize() > 0) {
                try { opened = new ZipFile("/proc/self/fd/" + fd.getFd()); }
                catch (IOException unsupported) { /* Some providers only allow streaming. */ }
            }
            if (opened != null) {
                try (ZipFile source = opened) { pack.read(source); }
                return;
            }
        }
        File spool = File.createTempFile("texture-import-", ".zip", cache);
        try {
            try (InputStream in = resolver.openInputStream(uri);
                 java.io.OutputStream out = Files.newOutputStream(spool.toPath())) {
                if (in == null) throw new IOException();
                long available = cache.getUsableSpace() - (64L << 20);
                byte[] data = new byte[1 << 18];
                for (int n; (n = in.read(data)) != -1;) {
                    if ((available -= n) < 0) throw new TexturePack.Invalid("Not enough space for this ZIP.");
                    out.write(data, 0, n);
                }
            }
            try (ZipFile source = new ZipFile(spool)) { pack.read(source); }
        } finally {
            spool.delete();
        }
    }

    static void readTree(ContentResolver resolver, Uri uri, TexturePack pack) throws IOException {
        children(resolver, uri, DocumentsContract.getTreeDocumentId(uri), "", pack, new HashSet<>(), 0);
    }

    private static void children(ContentResolver r, Uri tree, String id, String prefix, TexturePack pack,
                                 Set<String> seen, int depth) throws IOException {
        if (depth > 32 || seen.size() >= 100000 || !seen.add(id))
            throw new TexturePack.Invalid("Choose a single texture pack folder.");
        Uri list = DocumentsContract.buildChildDocumentsUriUsingTree(tree, id);
        String[] columns = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME,
                Document.COLUMN_MIME_TYPE, Document.COLUMN_SIZE};
        try (Cursor rows = r.query(list, columns, null, null, null)) {
            if (rows == null) throw new IOException();
            while (rows.moveToNext()) {
                String child = rows.getString(0), name = rows.getString(1);
                if (child == null || name == null || name.contains("/") || name.contains("\\"))
                    throw new TexturePack.Invalid("Invalid name in the texture folder.");
                if (Document.MIME_TYPE_DIR.equals(rows.getString(2))) {
                    children(r, tree, child, prefix + name + "/", pack, seen, depth + 1);
                } else {
                    Uri doc = DocumentsContract.buildDocumentUriUsingTree(tree, child);
                    long size = rows.isNull(3) ? -1 : rows.getLong(3);
                    pack.add(prefix + name, size, -1, () -> r.openInputStream(doc));
                }
            }
        }
    }
}
