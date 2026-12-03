// Compile-only stub (signatures only), never packed into the dex. Project Resurrection, issue #904.
package android.os;
public class Build {
    public static final String MANUFACTURER = String.valueOf("");  // not constants: read at run time, as on Android
    public static final String MODEL = String.valueOf("");
    public static class VERSION {
        public static final int SDK_INT = Integer.parseInt("0");   // not a constant: read at run time, as on Android
        public static final String RELEASE = String.valueOf("");
    }
}
