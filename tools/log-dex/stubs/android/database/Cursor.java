// Compile-only stub (signatures only), never packed into the dex. Project Resurrection, issue #904.
package android.database;
public interface Cursor extends java.io.Closeable {
    boolean moveToNext();
    long getLong(int column);
    String getString(int column);
}
