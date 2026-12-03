// Compile-only stub (signatures only), never packed into the dex. Project Resurrection, issue #904.
package android.content;
public abstract class ContentResolver {
    public final android.net.Uri insert(android.net.Uri uri, ContentValues values) { return null; }
    public final int update(android.net.Uri uri, ContentValues values, String where, String[] args) { return 0; }
    public final int delete(android.net.Uri uri, String where, String[] args) { return 0; }
    public final java.io.OutputStream openOutputStream(android.net.Uri uri) throws java.io.FileNotFoundException { return null; }
    public final android.database.Cursor query(android.net.Uri uri, String[] projection, String selection,
                                               String[] selectionArgs, String sortOrder) { return null; }
}
