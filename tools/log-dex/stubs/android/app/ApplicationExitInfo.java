// Compile-only stub (signatures only), never packed into the dex. Project Resurrection, issue #904.
package android.app;
public final class ApplicationExitInfo {                       // API 30
    public int getPid() { return 0; }
    public int getReason() { return 0; }
    public int getStatus() { return 0; }
    public int getImportance() { return 0; }
    public long getTimestamp() { return 0; }
    public long getPss() { return 0; }
    public long getRss() { return 0; }
    public String getDescription() { return null; }
    public String getProcessName() { return null; }
    public java.io.InputStream getTraceInputStream() throws java.io.IOException { return null; }
}
