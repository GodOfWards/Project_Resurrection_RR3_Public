.class public final Lcom/prr/PrrLog;
.super Ljava/lang/Object;
.source "PrrLog.java"

# interfaces
.implements Ljava/lang/Runnable;


# static fields
.field static final ANR:I = 0x6

.field static final AUTH:Ljava/util/regex/Pattern;

.field static final CRASH:Ljava/lang/String; = "rr3-crash-"

.field static final CRASH_KEEP:I = 0x5

.field static final CRASH_NATIVE:I = 0x5

.field static final CUT_OFF:J = 0x200000L

.field static final DIR:Ljava/lang/String; = "prr-log"

.field static final DOWNLOAD_KEEP:I = 0x3

.field static final DOWNLOAD_PATH:Ljava/lang/String; = "Download/RR3/"

.field static final EXITS_MAX:I = 0x10

.field static final IPV4:Ljava/util/regex/Pattern;

.field static final IPV6:Ljava/util/regex/Pattern;

.field static final KEYED:Ljava/util/regex/Pattern;

.field static final LOG:Ljava/lang/String; = "rr3-log"

.field static final LOG_OFF_BIT:I = 0x4

.field static final MASK:Ljava/lang/String; = "***"

.field static final MEMBER:Ljava/util/regex/Pattern;

.field static final MENU_FILE:Ljava/lang/String; = "debug_menu_settings.dat"

.field static final REASONS:[Ljava/lang/String;

.field static final REPORTED:[I

.field static final SESSIONS:I = 0x3

.field static final STATE_FILE:Ljava/lang/String; = "prr_log.dat"

.field static final TAG:Ljava/lang/String; = "PRR"

.field static final TAIL_BYTES:J = 0x80000L

.field static final TAIL_LINES:I = 0x1388

.field static final TOMBSTONE_LOGS:I = 0x12

.field static final TRACE_MAX:J = 0x800000L

.field static final UID:Ljava/util/regex/Pattern;

.field public static final VERSION:I = 0x2

.field static final WAIT_ACTIVITY_S:I = 0x78

.field private static volatile secrets:[Ljava/lang/String;

.field private static started:Z


# direct methods
.method static constructor <clinit>()V
    .registers 5

    const/16 v0, 0x11

    .line 109
    new-array v0, v0, [Ljava/lang/String;

    const-string v1, "UNKNOWN"

    const/4 v2, 0x0

    aput-object v1, v0, v2

    const/4 v1, 0x1

    const-string v3, "EXIT_SELF"

    aput-object v3, v0, v1

    const/4 v1, 0x2

    const-string v3, "SIGNALED"

    aput-object v3, v0, v1

    const/4 v1, 0x3

    const-string v3, "LOW_MEMORY"

    aput-object v3, v0, v1

    const/4 v1, 0x4

    const-string v3, "CRASH"

    aput-object v3, v0, v1

    const/4 v1, 0x5

    const-string v3, "CRASH_NATIVE"

    aput-object v3, v0, v1

    const/4 v1, 0x6

    const-string v3, "ANR"

    aput-object v3, v0, v1

    const/4 v1, 0x7

    const-string v3, "INITIALIZATION_FAILURE"

    aput-object v3, v0, v1

    const-string v1, "PERMISSION_CHANGE"

    const/16 v3, 0x8

    aput-object v1, v0, v3

    const/16 v1, 0x9

    const-string v4, "EXCESSIVE_RESOURCE_USAGE"

    aput-object v4, v0, v1

    const/16 v1, 0xa

    const-string v4, "USER_REQUESTED"

    aput-object v4, v0, v1

    const/16 v1, 0xb

    const-string v4, "USER_STOPPED"

    aput-object v4, v0, v1

    const/16 v1, 0xc

    const-string v4, "DEPENDENCY_DIED"

    aput-object v4, v0, v1

    const/16 v1, 0xd

    const-string v4, "OTHER"

    aput-object v4, v0, v1

    const/16 v1, 0xe

    const-string v4, "FREEZER"

    aput-object v4, v0, v1

    const/16 v1, 0xf

    const-string v4, "PACKAGE_STATE_CHANGE"

    aput-object v4, v0, v1

    const/16 v1, 0x10

    const-string v4, "PACKAGE_UPDATED"

    aput-object v4, v0, v1

    sput-object v0, Lcom/prr/PrrLog;->REASONS:[Ljava/lang/String;

    .line 112
    new-array v0, v3, [I

    fill-array-data v0, :array_a0

    sput-object v0, Lcom/prr/PrrLog;->REPORTED:[I

    .line 117
    const-string v0, "(?i)((?:token|secret|password|passwd|x-prr-att|x-prr-sig)\"?\\s*[:=]\\s*\"?)[^\\s\\],;\"\')}&]+"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->KEYED:Ljava/util/regex/Pattern;

    .line 119
    const-string v0, "(?i)((?:proxy-)?authorization\"?\\s*[:=]\\s*).+"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->AUTH:Ljava/util/regex/Pattern;

    .line 120
    const-string v0, "(?i)(device\\s*uid\\s*[:=]\\s*)\\S+"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->UID:Ljava/util/regex/Pattern;

    .line 121
    const-string v0, "(?<![\\d.])(?:\\d{1,3}\\.){3}\\d{1,3}(?![\\d.])"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->IPV4:Ljava/util/regex/Pattern;

    .line 122
    const-string v0, "(?<![0-9A-Za-z:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![0-9A-Za-z:])"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->IPV6:Ljava/util/regex/Pattern;

    .line 124
    const-string v0, "(?i)memberid\\s*[:=]\\s*(\\d{3,})"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    sput-object v0, Lcom/prr/PrrLog;->MEMBER:Ljava/util/regex/Pattern;

    .line 127
    new-array v0, v2, [Ljava/lang/String;

    sput-object v0, Lcom/prr/PrrLog;->secrets:[Ljava/lang/String;

    return-void

    :array_a0
    .array-data 4
        0x2
        0x3
        0x4
        0x5
        0x6
        0x7
        0x9
        0xc
    .end array-data
.end method

.method public constructor <init>()V
    .registers 1

    .line 87
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private static addSecret(Ljava/util/List;Ljava/lang/String;)V
    .registers 4
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "(",
            "Ljava/util/List<",
            "Ljava/lang/String;",
            ">;",
            "Ljava/lang/String;",
            ")V"
        }
    .end annotation

    if-eqz p1, :cond_13

    .line 302
    invoke-virtual {p1}, Ljava/lang/String;->length()I

    move-result v0

    const/16 v1, 0x8

    if-lt v0, v1, :cond_13

    invoke-interface {p0, p1}, Ljava/util/List;->contains(Ljava/lang/Object;)Z

    move-result v0

    if-nez v0, :cond_13

    .line 303
    invoke-interface {p0, p1}, Ljava/util/List;->add(Ljava/lang/Object;)Z

    :cond_13
    return-void
.end method

.method private static copy(Ljava/io/InputStream;Ljava/io/OutputStream;J)V
    .registers 12
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation

    const/16 v0, 0x4000

    .line 745
    new-array v1, v0, [B

    const-wide/16 v2, 0x0

    :goto_6
    cmp-long v4, v2, p2

    if-gez v4, :cond_1f

    int-to-long v4, v0

    sub-long v6, p2, v2

    .line 748
    invoke-static {v4, v5, v6, v7}, Ljava/lang/Math;->min(JJ)J

    move-result-wide v4

    long-to-int v5, v4

    const/4 v4, 0x0

    invoke-virtual {p0, v1, v4, v5}, Ljava/io/InputStream;->read([BII)I

    move-result v5

    if-lez v5, :cond_1f

    .line 749
    invoke-virtual {p1, v1, v4, v5}, Ljava/io/OutputStream;->write([BII)V

    int-to-long v4, v5

    add-long/2addr v2, v4

    goto :goto_6

    :cond_1f
    return-void
.end method

.method private static crashZip(Landroid/app/Activity;Ljava/io/File;Landroid/app/ApplicationExitInfo;Ljava/util/List;)Ljava/io/File;
    .registers 20
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "(",
            "Landroid/app/Activity;",
            "Ljava/io/File;",
            "Landroid/app/ApplicationExitInfo;",
            "Ljava/util/List<",
            "Ljava/lang/String;",
            ">;)",
            "Ljava/io/File;"
        }
    .end annotation

    move-object/from16 v0, p1

    const-string v1, "--pid="

    if-eqz p2, :cond_b

    .line 609
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getTimestamp()J

    move-result-wide v2

    goto :goto_f

    :cond_b
    invoke-static {}, Ljava/lang/System;->currentTimeMillis()J

    move-result-wide v2

    .line 610
    :goto_f
    new-instance v4, Ljava/lang/StringBuilder;

    const-string v5, "rr3-crash-"

    invoke-direct {v4, v5}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    new-instance v5, Ljava/text/SimpleDateFormat;

    const-string v6, "yyyyMMdd-HHmmss"

    sget-object v7, Ljava/util/Locale;->US:Ljava/util/Locale;

    invoke-direct {v5, v6, v7}, Ljava/text/SimpleDateFormat;-><init>(Ljava/lang/String;Ljava/util/Locale;)V

    new-instance v6, Ljava/util/Date;

    invoke-direct {v6, v2, v3}, Ljava/util/Date;-><init>(J)V

    invoke-virtual {v5, v6}, Ljava/text/SimpleDateFormat;->format(Ljava/util/Date;)Ljava/lang/String;

    move-result-object v5

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    const-string v5, ".zip"

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v4

    .line 611
    new-instance v5, Ljava/io/File;

    invoke-direct {v5, v0, v4}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 612
    invoke-virtual {v5}, Ljava/io/File;->exists()Z

    move-result v6

    const/4 v7, 0x0

    if-eqz v6, :cond_43

    return-object v7

    .line 615
    :cond_43
    new-instance v6, Ljava/io/File;

    new-instance v8, Ljava/lang/StringBuilder;

    invoke-direct {v8}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {v8, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    const-string v8, ".tmp"

    invoke-virtual {v4, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v4

    invoke-direct {v6, v0, v4}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 616
    :try_start_5b
    new-instance v4, Ljava/util/zip/ZipOutputStream;

    new-instance v8, Ljava/io/FileOutputStream;

    invoke-direct {v8, v6}, Ljava/io/FileOutputStream;-><init>(Ljava/io/File;)V

    invoke-direct {v4, v8}, Ljava/util/zip/ZipOutputStream;-><init>(Ljava/io/OutputStream;)V
    :try_end_65
    .catchall {:try_start_5b .. :try_end_65} :catchall_2af

    .line 617
    :try_start_65
    new-instance v8, Ljava/lang/StringBuilder;

    invoke-direct {v8}, Ljava/lang/StringBuilder;-><init>()V

    .line 618
    const-string v9, "Project Resurrection crash report (log-dex v"

    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    const/4 v10, 0x2

    invoke-virtual {v9, v10}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v9

    const-string v11, ")\n"

    invoke-virtual {v9, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    .line 619
    const-string v9, "written "

    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    invoke-static {}, Ljava/lang/System;->currentTimeMillis()J

    move-result-wide v11

    invoke-static {v11, v12}, Lcom/prr/PrrLog;->when(J)Ljava/lang/String;

    move-result-object v11

    invoke-virtual {v9, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    const/16 v11, 0xa

    invoke-virtual {v9, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 620
    const-string v9, "Android "

    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    sget-object v12, Landroid/os/Build$VERSION;->RELEASE:Ljava/lang/String;

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    const-string v12, " (SDK "

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    sget v12, Landroid/os/Build$VERSION;->SDK_INT:I

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v9

    const-string v12, "), "

    .line 621
    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    sget-object v12, Landroid/os/Build;->MANUFACTURER:Ljava/lang/String;

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    const/16 v12, 0x20

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    move-result-object v9

    sget-object v12, Landroid/os/Build;->MODEL:Ljava/lang/String;

    invoke-virtual {v9, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    invoke-virtual {v9, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    const/4 v9, 0x6

    const/4 v12, 0x0

    const/4 v13, 0x5

    if-eqz p2, :cond_1d8

    .line 625
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getPid()I

    move-result v14

    .line 626
    const-string v15, "exit "

    invoke-virtual {v8, v15}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v15

    invoke-static {v2, v3}, Lcom/prr/PrrLog;->when(J)Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v15, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 627
    const-string v2, "reason "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v3

    invoke-static {v3}, Lcom/prr/PrrLog;->reasonName(I)Ljava/lang/String;

    move-result-object v3

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 628
    const-string v2, "status "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getStatus()I

    move-result v3

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v2

    .line 629
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v3

    if-eq v3, v13, :cond_111

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v3

    if-ne v3, v10, :cond_10e

    goto :goto_111

    :cond_10e
    const-string v3, ""

    goto :goto_113

    :cond_111
    :goto_111
    const-string v3, " (signal)"

    :goto_113
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 630
    const-string v2, "process "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getProcessName()Ljava/lang/String;

    move-result-object v3

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    const-string v3, ", pid "

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v14}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 631
    const-string v2, "importance "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getImportance()I

    move-result v3

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 632
    const-string v2, "pss "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    move/from16 p3, v14

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getPss()J

    move-result-wide v13

    invoke-virtual {v2, v13, v14}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;

    move-result-object v2

    const-string v13, " KB, rss "

    invoke-virtual {v2, v13}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getRss()J

    move-result-wide v13

    invoke-virtual {v2, v13, v14}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;

    move-result-object v2

    const-string v13, " KB\n"

    invoke-virtual {v2, v13}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    .line 633
    const-string v2, "description "

    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getDescription()Ljava/lang/String;

    move-result-object v13

    if-nez v13, :cond_178

    const-string v13, "-"

    goto :goto_180

    :cond_178
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getDescription()Ljava/lang/String;

    move-result-object v13

    invoke-static {v13}, Lcom/prr/PrrLog;->mask(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v13

    :goto_180
    invoke-virtual {v2, v13}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    .line 634
    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    const/4 v2, 0x7

    .line 635
    new-array v2, v2, [Ljava/lang/String;

    const-string v13, "logcat"

    aput-object v13, v2, v12

    const-string v12, "-d"

    const/4 v13, 0x1

    aput-object v12, v2, v13

    const-string v12, "-v"

    aput-object v12, v2, v10

    const-string v10, "threadtime"

    const/4 v12, 0x3

    aput-object v10, v2, v12

    const-string v10, "-b"

    const/4 v12, 0x4

    aput-object v10, v2, v12

    const-string v10, "main,system,crash"

    const/4 v3, 0x5

    aput-object v10, v2, v3

    new-instance v10, Ljava/lang/StringBuilder;

    invoke-direct {v10, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    move/from16 v1, p3

    invoke-virtual {v10, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v10}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v10

    aput-object v10, v2, v9

    invoke-static {v2}, Lcom/prr/PrrLog;->logcat([Ljava/lang/String;)Ljava/util/List;

    move-result-object v2

    .line 637
    const-string v10, "\n--- logcat of pid "

    invoke-virtual {v8, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v10, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v10

    const-string v12, " (main, system, crash; last "

    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    const/16 v12, 0x1388

    .line 638
    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v10

    const-string v12, " lines) ---\n"

    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move v12, v1

    goto :goto_1df

    .line 640
    :cond_1d8
    const-string v1, "\n--- logcat crash buffer ---\n"

    invoke-virtual {v8, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-object/from16 v2, p3

    .line 642
    :goto_1df
    invoke-interface {v2}, Ljava/util/List;->iterator()Ljava/util/Iterator;

    move-result-object v1

    :goto_1e3
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z

    move-result v2

    if-eqz v2, :cond_1f7

    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;

    move-result-object v2

    check-cast v2, Ljava/lang/String;

    .line 643
    invoke-virtual {v8, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v11}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    goto :goto_1e3

    .line 645
    :cond_1f7
    new-instance v1, Ljava/util/zip/ZipEntry;

    const-string v2, "report.txt"

    invoke-direct {v1, v2}, Ljava/util/zip/ZipEntry;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v1}, Ljava/util/zip/ZipOutputStream;->putNextEntry(Ljava/util/zip/ZipEntry;)V

    .line 646
    invoke-virtual {v8}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v1

    const-string v2, "UTF-8"

    invoke-virtual {v1, v2}, Ljava/lang/String;->getBytes(Ljava/lang/String;)[B

    move-result-object v1

    invoke-virtual {v4, v1}, Ljava/util/zip/ZipOutputStream;->write([B)V

    .line 647
    invoke-virtual {v4}, Ljava/util/zip/ZipOutputStream;->closeEntry()V

    .line 648
    invoke-static {v0, v12}, Lcom/prr/PrrLog;->sessionLog(Ljava/io/File;I)Ljava/io/File;

    move-result-object v0

    if-eqz v0, :cond_227

    .line 650
    new-instance v1, Ljava/util/zip/ZipEntry;

    const-string v2, "session-log.txt"

    invoke-direct {v1, v2}, Ljava/util/zip/ZipEntry;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v1}, Ljava/util/zip/ZipOutputStream;->putNextEntry(Ljava/util/zip/ZipEntry;)V

    .line 651
    invoke-static {v0, v4}, Lcom/prr/PrrLog;->tail(Ljava/io/File;Ljava/io/OutputStream;)V

    .line 652
    invoke-virtual {v4}, Ljava/util/zip/ZipOutputStream;->closeEntry()V

    :cond_227
    if-eqz p2, :cond_27b

    .line 654
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v0

    const/4 v1, 0x5

    if-eq v0, v1, :cond_236

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v0
    :try_end_234
    .catchall {:try_start_65 .. :try_end_234} :catchall_2a3

    if-ne v0, v9, :cond_27b

    .line 657
    :cond_236
    :try_start_236
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getTraceInputStream()Ljava/io/InputStream;

    move-result-object v0
    :try_end_23a
    .catchall {:try_start_236 .. :try_end_23a} :catchall_23b

    goto :goto_23d

    :catchall_23b
    nop

    move-object v0, v7

    :goto_23d
    if-eqz v0, :cond_27b

    .line 662
    :try_start_23f
    new-instance v1, Ljava/io/ByteArrayOutputStream;

    invoke-direct {v1}, Ljava/io/ByteArrayOutputStream;-><init>()V

    const-wide/32 v8, 0x800000

    .line 663
    invoke-static {v0, v1, v8, v9}, Lcom/prr/PrrLog;->copy(Ljava/io/InputStream;Ljava/io/OutputStream;J)V

    .line 664
    invoke-virtual {v0}, Ljava/io/InputStream;->close()V

    .line 665
    invoke-virtual {v1}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B

    move-result-object v0

    .line 666
    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v1

    const/4 v2, 0x5

    if-ne v1, v2, :cond_261

    const/16 v1, 0x12

    .line 667
    invoke-static {v0, v1}, Lcom/prr/PrrLog;->dropField([BI)[B

    move-result-object v1

    if-eqz v1, :cond_261

    move-object v0, v1

    .line 672
    :cond_261
    new-instance v1, Ljava/util/zip/ZipEntry;

    invoke-virtual/range {p2 .. p2}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v2

    const/4 v3, 0x5

    if-ne v2, v3, :cond_26d

    const-string v2, "tombstone.pb"

    goto :goto_26f

    :cond_26d
    const-string v2, "anr-trace.txt"

    :goto_26f
    invoke-direct {v1, v2}, Ljava/util/zip/ZipEntry;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v1}, Ljava/util/zip/ZipOutputStream;->putNextEntry(Ljava/util/zip/ZipEntry;)V

    .line 673
    invoke-virtual {v4, v0}, Ljava/util/zip/ZipOutputStream;->write([B)V

    .line 674
    invoke-virtual {v4}, Ljava/util/zip/ZipOutputStream;->closeEntry()V
    :try_end_27b
    .catchall {:try_start_23f .. :try_end_27b} :catchall_2a3

    .line 677
    :cond_27b
    :try_start_27b
    invoke-virtual {v4}, Ljava/util/zip/ZipOutputStream;->close()V
    :try_end_27e
    .catchall {:try_start_27b .. :try_end_27e} :catchall_2af

    .line 682
    invoke-virtual {v6, v5}, Ljava/io/File;->renameTo(Ljava/io/File;)Z

    move-result v0

    if-nez v0, :cond_288

    .line 683
    invoke-virtual {v6}, Ljava/io/File;->delete()Z

    return-object v7

    :cond_288
    move-object/from16 v0, p0

    .line 687
    :try_start_28a
    invoke-static {v0, v5}, Lcom/prr/PrrLog;->toDownloads(Landroid/app/Activity;Ljava/io/File;)V
    :try_end_28d
    .catchall {:try_start_28a .. :try_end_28d} :catchall_28e

    goto :goto_2a2

    :catchall_28e
    move-exception v0

    move-object v1, v0

    .line 689
    new-instance v0, Ljava/lang/StringBuilder;

    const-string v2, "copy to Download failed: "

    invoke-direct {v0, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object v0

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    invoke-static {v0}, Lcom/prr/PrrLog;->log(Ljava/lang/String;)V

    :goto_2a2
    return-object v5

    :catchall_2a3
    move-exception v0

    move-object v1, v0

    .line 616
    :try_start_2a5
    invoke-virtual {v4}, Ljava/util/zip/ZipOutputStream;->close()V
    :try_end_2a8
    .catchall {:try_start_2a5 .. :try_end_2a8} :catchall_2a9

    goto :goto_2ae

    :catchall_2a9
    move-exception v0

    move-object v2, v0

    :try_start_2ab
    invoke-virtual {v1, v2}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_2ae
    throw v1
    :try_end_2af
    .catchall {:try_start_2ab .. :try_end_2af} :catchall_2af

    :catchall_2af
    move-exception v0

    .line 678
    invoke-virtual {v6}, Ljava/io/File;->delete()Z

    .line 679
    new-instance v1, Ljava/lang/StringBuilder;

    const-string v2, "crash report failed: "

    invoke-direct {v1, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v1, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object v0

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    invoke-static {v0}, Lcom/prr/PrrLog;->log(Ljava/lang/String;)V

    return-object v7
.end method

.method private static docFile(Landroid/app/Activity;Ljava/lang/String;)Ljava/io/File;
    .registers 8

    const/4 v0, 0x2

    .line 238
    new-array v1, v0, [Ljava/io/File;

    const/4 v2, 0x0

    invoke-virtual {p0, v2}, Landroid/app/Activity;->getExternalFilesDir(Ljava/lang/String;)Ljava/io/File;

    move-result-object v3

    const/4 v4, 0x0

    aput-object v3, v1, v4

    const/4 v3, 0x1

    invoke-virtual {p0}, Landroid/app/Activity;->getFilesDir()Ljava/io/File;

    move-result-object p0

    aput-object p0, v1, v3

    :goto_12
    if-ge v4, v0, :cond_33

    aget-object p0, v1, v4

    if-eqz p0, :cond_30

    .line 239
    new-instance v3, Ljava/io/File;

    const-string v5, "doc"

    invoke-direct {v3, p0, v5}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {v3}, Ljava/io/File;->isDirectory()Z

    move-result v3

    if-eqz v3, :cond_30

    .line 240
    new-instance v0, Ljava/io/File;

    new-instance v1, Ljava/io/File;

    invoke-direct {v1, p0, v5}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-direct {v0, v1, p1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    return-object v0

    :cond_30
    add-int/lit8 v4, v4, 0x1

    goto :goto_12

    :cond_33
    return-object v2
.end method

.method static dropField([BI)[B
    .registers 18

    move-object/from16 v0, p0

    .line 828
    new-instance v1, Ljava/io/ByteArrayOutputStream;

    array-length v2, v0

    invoke-direct {v1, v2}, Ljava/io/ByteArrayOutputStream;-><init>(I)V

    const/4 v3, 0x0

    .line 830
    :goto_9
    array-length v4, v0

    if-ge v3, v4, :cond_9b

    const-wide/16 v4, 0x0

    move v6, v3

    move-wide v8, v4

    const/4 v7, 0x0

    .line 835
    :goto_11
    array-length v10, v0

    const/4 v11, 0x0

    if-ge v6, v10, :cond_99

    const/16 v10, 0x3f

    if-le v7, v10, :cond_1b

    goto/16 :goto_99

    :cond_1b
    add-int/lit8 v12, v6, 0x1

    .line 838
    aget-byte v6, v0, v6

    and-int/lit16 v13, v6, 0xff

    and-int/lit8 v6, v6, 0x7f

    int-to-long v14, v6

    shl-long/2addr v14, v7

    or-long/2addr v8, v14

    add-int/lit8 v7, v7, 0x7

    const/16 v6, 0x80

    if-ge v13, v6, :cond_94

    const-wide/16 v13, 0x7

    and-long/2addr v13, v8

    long-to-int v7, v13

    if-nez v7, :cond_40

    .line 849
    :cond_32
    array-length v7, v0

    if-lt v12, v7, :cond_36

    return-object v11

    :cond_36
    add-int/lit8 v7, v12, 0x1

    .line 852
    aget-byte v10, v0, v12

    and-int/2addr v10, v6

    move v12, v7

    if-nez v10, :cond_32

    move-wide v6, v4

    goto :goto_68

    :cond_40
    const/4 v13, 0x1

    if-ne v7, v13, :cond_46

    const-wide/16 v6, 0x8

    goto :goto_68

    :cond_46
    const/4 v13, 0x5

    if-ne v7, v13, :cond_4c

    const-wide/16 v6, 0x4

    goto :goto_68

    :cond_4c
    const/4 v13, 0x2

    if-ne v7, v13, :cond_92

    move-wide v13, v4

    const/4 v7, 0x0

    .line 865
    :goto_51
    array-length v15, v0

    if-ge v12, v15, :cond_90

    if-le v7, v10, :cond_57

    goto :goto_90

    :cond_57
    add-int/lit8 v15, v12, 0x1

    .line 868
    aget-byte v12, v0, v12

    and-int/lit16 v2, v12, 0xff

    and-int/lit8 v12, v12, 0x7f

    int-to-long v10, v12

    shl-long/2addr v10, v7

    or-long/2addr v13, v10

    add-int/lit8 v7, v7, 0x7

    if-ge v2, v6, :cond_89

    move-wide v6, v13

    move v12, v15

    :goto_68
    cmp-long v2, v6, v4

    if-ltz v2, :cond_87

    .line 878
    array-length v2, v0

    sub-int/2addr v2, v12

    int-to-long v4, v2

    cmp-long v2, v6, v4

    if-lez v2, :cond_74

    goto :goto_87

    :cond_74
    long-to-int v2, v6

    add-int/2addr v12, v2

    const/4 v2, 0x3

    ushr-long v4, v8, v2

    move/from16 v2, p1

    int-to-long v6, v2

    cmp-long v8, v4, v6

    if-eqz v8, :cond_85

    sub-int v4, v12, v3

    .line 883
    invoke-virtual {v1, v0, v3, v4}, Ljava/io/ByteArrayOutputStream;->write([BII)V

    :cond_85
    move v3, v12

    goto :goto_9

    :cond_87
    :goto_87
    const/4 v10, 0x0

    return-object v10

    :cond_89
    move/from16 v2, p1

    move v12, v15

    const/16 v10, 0x3f

    const/4 v11, 0x0

    goto :goto_51

    :cond_90
    :goto_90
    move-object v10, v11

    return-object v10

    :cond_92
    move-object v10, v11

    return-object v10

    :cond_94
    move/from16 v2, p1

    move v6, v12

    goto/16 :goto_11

    :cond_99
    :goto_99
    move-object v10, v11

    return-object v10

    .line 886
    :cond_9b
    invoke-virtual {v1}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B

    move-result-object v0

    return-object v0
.end method

.method private static hasHexLetter(Ljava/lang/String;)Z
    .registers 5

    const/4 v0, 0x0

    const/4 v1, 0x0

    .line 400
    :goto_2
    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result v2

    if-ge v1, v2, :cond_1c

    .line 401
    invoke-virtual {p0, v1}, Ljava/lang/String;->charAt(I)C

    move-result v2

    or-int/lit8 v2, v2, 0x20

    int-to-char v2, v2

    const/16 v3, 0x61

    if-lt v2, v3, :cond_19

    const/16 v3, 0x66

    if-gt v2, v3, :cond_19

    const/4 p0, 0x1

    return p0

    :cond_19
    add-int/lit8 v1, v1, 0x1

    goto :goto_2

    :cond_1c
    return v0
.end method

.method private static header(Landroid/app/Activity;I)Ljava/lang/String;
    .registers 6

    .line 467
    new-instance v0, Ljava/lang/StringBuilder;

    const-string v1, "# Project Resurrection game log (log-dex v2)\n# pid "

    invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    .line 469
    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object p1

    const-string v1, ", started "

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    invoke-static {}, Ljava/lang/System;->currentTimeMillis()J

    move-result-wide v1

    invoke-static {v1, v2}, Lcom/prr/PrrLog;->when(J)Ljava/lang/String;

    move-result-object v1

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    const-string v1, "\n# Android "

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    .line 470
    sget-object p1, Landroid/os/Build$VERSION;->RELEASE:Ljava/lang/String;

    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    const-string v1, " (SDK "

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    sget v1, Landroid/os/Build$VERSION;->SDK_INT:I

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object p1

    const-string v1, "), "

    .line 471
    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    sget-object v1, Landroid/os/Build;->MANUFACTURER:Ljava/lang/String;

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    const/16 v1, 0x20

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    move-result-object p1

    sget-object v1, Landroid/os/Build;->MODEL:Ljava/lang/String;

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p1

    const/16 v1, 0xa

    invoke-virtual {p1, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 473
    :try_start_51
    new-instance p1, Ljava/io/File;

    invoke-virtual {p0}, Landroid/app/Activity;->getApplicationInfo()Landroid/content/pm/ApplicationInfo;

    move-result-object p0

    iget-object p0, p0, Landroid/content/pm/ApplicationInfo;->sourceDir:Ljava/lang/String;

    invoke-direct {p1, p0}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    .line 474
    const-string p0, "# APK "

    invoke-virtual {v0, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p1}, Ljava/io/File;->length()J

    move-result-wide v2

    invoke-virtual {p0, v2, v3}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;

    move-result-object p0

    const-string v2, " bytes, installed "

    invoke-virtual {p0, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p1}, Ljava/io/File;->lastModified()J

    move-result-wide v2

    invoke-static {v2, v3}, Lcom/prr/PrrLog;->when(J)Ljava/lang/String;

    move-result-object p1

    invoke-virtual {p0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    .line 475
    invoke-virtual {p0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    :try_end_7f
    .catchall {:try_start_51 .. :try_end_7f} :catchall_7f

    .line 479
    :catchall_7f
    const-string p0, "# masked: tokens, secrets, device UID, IP addresses; the member id is kept\n"

    invoke-virtual {v0, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    .line 480
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    return-object p0
.end method

.method static hex([B)Ljava/lang/String;
    .registers 7

    .line 892
    new-instance v0, Ljava/lang/StringBuilder;

    invoke-direct {v0}, Ljava/lang/StringBuilder;-><init>()V

    .line 893
    array-length v1, p0

    const/4 v2, 0x0

    :goto_7
    if-ge v2, v1, :cond_25

    aget-byte v3, p0, v2

    shr-int/lit8 v4, v3, 0x4

    and-int/lit8 v4, v4, 0xf

    const/16 v5, 0x10

    .line 894
    invoke-static {v4, v5}, Ljava/lang/Character;->forDigit(II)C

    move-result v4

    invoke-virtual {v0, v4}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    move-result-object v4

    and-int/lit8 v3, v3, 0xf

    invoke-static {v3, v5}, Ljava/lang/Character;->forDigit(II)C

    move-result v3

    invoke-virtual {v4, v3}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    add-int/lit8 v2, v2, 0x1

    goto :goto_7

    .line 896
    :cond_25
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    return-object p0
.end method

.method static key(Ljava/lang/String;)Ljava/lang/String;
    .registers 3

    .line 413
    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result v0

    const/16 v1, 0x12

    if-le v0, v1, :cond_c

    invoke-virtual {p0, v1}, Ljava/lang/String;->substring(I)Ljava/lang/String;

    move-result-object p0

    :cond_c
    return-object p0
.end method

.method private static live(Landroid/app/Activity;Ljava/io/File;Ljava/lang/String;)V
    .registers 15
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/lang/Exception;
        }
    .end annotation

    .line 417
    const-string v0, "UTF-8"

    const-string v1, "rr3-log.txt"

    .line 0
    const-string v2, "log: "

    .line 417
    invoke-static {}, Landroid/os/Process;->myPid()I

    move-result v3

    .line 418
    invoke-static {}, Ljava/lang/Runtime;->getRuntime()Ljava/lang/Runtime;

    move-result-object v4

    const/4 v5, 0x4

    new-array v5, v5, [Ljava/lang/String;

    const-string v6, "logcat"

    const/4 v7, 0x0

    aput-object v6, v5, v7

    const-string v6, "-v"

    const/4 v8, 0x1

    aput-object v6, v5, v8

    const/4 v6, 0x2

    const-string v9, "threadtime"

    aput-object v9, v5, v6

    new-instance v6, Ljava/lang/StringBuilder;

    const-string v9, "--pid="

    invoke-direct {v6, v9}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v6, v3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v6

    invoke-virtual {v6}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v6

    const/4 v9, 0x3

    aput-object v6, v5, v9

    invoke-virtual {v4, v5}, Ljava/lang/Runtime;->exec([Ljava/lang/String;)Ljava/lang/Process;

    move-result-object v4

    .line 419
    :try_start_36
    new-instance v5, Ljava/io/BufferedWriter;

    new-instance v6, Ljava/io/OutputStreamWriter;

    new-instance v9, Ljava/io/FileOutputStream;

    new-instance v10, Ljava/io/File;

    invoke-direct {v10, p1, v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-direct {v9, v10}, Ljava/io/FileOutputStream;-><init>(Ljava/io/File;)V

    invoke-direct {v6, v9, v0}, Ljava/io/OutputStreamWriter;-><init>(Ljava/io/OutputStream;Ljava/lang/String;)V

    const/16 v9, 0x4000

    invoke-direct {v5, v6, v9}, Ljava/io/BufferedWriter;-><init>(Ljava/io/Writer;I)V
    :try_end_4c
    .catchall {:try_start_36 .. :try_end_4c} :catchall_12c

    .line 421
    :try_start_4c
    new-instance v6, Ljava/io/BufferedReader;

    new-instance v10, Ljava/io/InputStreamReader;

    invoke-virtual {v4}, Ljava/lang/Process;->getInputStream()Ljava/io/InputStream;

    move-result-object v11

    invoke-direct {v10, v11, v0}, Ljava/io/InputStreamReader;-><init>(Ljava/io/InputStream;Ljava/lang/String;)V

    invoke-direct {v6, v10, v9}, Ljava/io/BufferedReader;-><init>(Ljava/io/Reader;I)V
    :try_end_5a
    .catchall {:try_start_4c .. :try_end_5a} :catchall_122

    .line 422
    :try_start_5a
    new-instance v0, Ljava/lang/StringBuilder;

    invoke-direct {v0}, Ljava/lang/StringBuilder;-><init>()V

    invoke-static {p0, v3}, Lcom/prr/PrrLog;->header(Landroid/app/Activity;I)Ljava/lang/String;

    move-result-object p0

    invoke-virtual {v0, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0, p2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    .line 423
    invoke-virtual {v5, p0}, Ljava/io/BufferedWriter;->write(Ljava/lang/String;)V

    .line 424
    invoke-virtual {v5}, Ljava/io/BufferedWriter;->flush()V

    .line 425
    new-instance p2, Ljava/lang/StringBuilder;

    invoke-direct {p2, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    new-instance v0, Ljava/io/File;

    invoke-direct {v0, p1, v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {p2, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object p1

    invoke-virtual {p1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p1

    invoke-static {p1}, Lcom/prr/PrrLog;->log(Ljava/lang/String;)V

    .line 426
    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result p0

    int-to-long p0, p0

    const/4 p2, 0x0

    const/4 v0, 0x0

    const/4 v1, 0x0

    .line 431
    :cond_92
    :goto_92
    invoke-virtual {v6}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;

    move-result-object v2

    if-eqz v2, :cond_10e

    .line 432
    invoke-static {v2}, Lcom/prr/PrrLog;->key(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v3

    .line 433
    invoke-virtual {v3, p2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v9

    if-eqz v9, :cond_a5

    add-int/lit8 v0, v0, 0x1

    goto :goto_104

    .line 436
    :cond_a5
    new-instance p2, Ljava/lang/StringBuilder;

    invoke-direct {p2}, Ljava/lang/StringBuilder;-><init>()V

    if-lez v0, :cond_bc

    .line 438
    const-string v9, "    (previous line repeated "

    invoke-virtual {p2, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    invoke-virtual {v9, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v0

    const-string v9, " times)\n"

    invoke-virtual {v0, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const/4 v0, 0x0

    :cond_bc
    const/16 v9, 0xa

    if-nez v1, :cond_de

    .line 443
    sget-object v10, Lcom/prr/PrrLog;->MEMBER:Ljava/util/regex/Pattern;

    invoke-virtual {v10, v2}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v10

    .line 444
    invoke-virtual {v10}, Ljava/util/regex/Matcher;->find()Z

    move-result v11

    if-eqz v11, :cond_de

    .line 445
    const-string v1, "# member id "

    invoke-virtual {p2, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v1

    invoke-virtual {v10, v8}, Ljava/util/regex/Matcher;->group(I)Ljava/lang/String;

    move-result-object v10

    invoke-virtual {v1, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v1

    invoke-virtual {v1, v9}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    const/4 v1, 0x1

    .line 449
    :cond_de
    invoke-static {v2}, Lcom/prr/PrrLog;->mask(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v2

    invoke-virtual {p2, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, v9}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 450
    invoke-virtual {p2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v5, v2}, Ljava/io/BufferedWriter;->write(Ljava/lang/String;)V

    .line 451
    invoke-virtual {p2}, Ljava/lang/StringBuilder;->length()I

    move-result p2

    int-to-long v9, p2

    add-long/2addr p0, v9

    const-wide/32 v9, 0x200000

    cmp-long p2, p0, v9

    if-ltz p2, :cond_103

    .line 453
    const-string p0, "# cut off at 2 MB (log-dex v2): the rest of this session is not kept\n"

    invoke-virtual {v5, p0}, Ljava/io/BufferedWriter;->write(Ljava/lang/String;)V

    goto :goto_10e

    :cond_103
    move-object p2, v3

    .line 457
    :goto_104
    invoke-virtual {v6}, Ljava/io/BufferedReader;->ready()Z

    move-result v2

    if-nez v2, :cond_92

    .line 458
    invoke-virtual {v5}, Ljava/io/BufferedWriter;->flush()V
    :try_end_10d
    .catchall {:try_start_5a .. :try_end_10d} :catchall_118

    goto :goto_92

    .line 461
    :cond_10e
    :goto_10e
    :try_start_10e
    invoke-virtual {v6}, Ljava/io/BufferedReader;->close()V
    :try_end_111
    .catchall {:try_start_10e .. :try_end_111} :catchall_122

    :try_start_111
    invoke-virtual {v5}, Ljava/io/BufferedWriter;->close()V
    :try_end_114
    .catchall {:try_start_111 .. :try_end_114} :catchall_12c

    .line 462
    invoke-virtual {v4}, Ljava/lang/Process;->destroy()V

    return-void

    :catchall_118
    move-exception p0

    .line 419
    :try_start_119
    invoke-virtual {v6}, Ljava/io/BufferedReader;->close()V
    :try_end_11c
    .catchall {:try_start_119 .. :try_end_11c} :catchall_11d

    goto :goto_121

    :catchall_11d
    move-exception p1

    :try_start_11e
    invoke-virtual {p0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_121
    throw p0
    :try_end_122
    .catchall {:try_start_11e .. :try_end_122} :catchall_122

    :catchall_122
    move-exception p0

    :try_start_123
    invoke-virtual {v5}, Ljava/io/BufferedWriter;->close()V
    :try_end_126
    .catchall {:try_start_123 .. :try_end_126} :catchall_127

    goto :goto_12b

    :catchall_127
    move-exception p1

    :try_start_128
    invoke-virtual {p0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_12b
    throw p0
    :try_end_12c
    .catchall {:try_start_128 .. :try_end_12c} :catchall_12c

    :catchall_12c
    move-exception p0

    .line 462
    invoke-virtual {v4}, Ljava/lang/Process;->destroy()V

    .line 463
    throw p0
.end method

.method static loadSecrets(Landroid/app/Activity;)V
    .registers 6

    .line 269
    new-instance v0, Ljava/util/ArrayList;

    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V

    .line 271
    :try_start_5
    invoke-virtual {p0}, Landroid/app/Activity;->getContentResolver()Landroid/content/ContentResolver;

    move-result-object v1

    const-string v2, "android_id"

    invoke-static {v1, v2}, Landroid/provider/Settings$Secure;->getString(Landroid/content/ContentResolver;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    invoke-static {v0, v1}, Lcom/prr/PrrLog;->addSecret(Ljava/util/List;Ljava/lang/String;)V
    :try_end_12
    .catchall {:try_start_5 .. :try_end_12} :catchall_13

    goto :goto_14

    :catchall_13
    nop

    .line 275
    :goto_14
    const-string v1, "prr_secret.dat"

    invoke-static {p0, v1}, Lcom/prr/PrrLog;->docFile(Landroid/app/Activity;Ljava/lang/String;)Ljava/io/File;

    move-result-object v1

    const/16 v2, 0x1000

    invoke-static {v1, v2}, Lcom/prr/PrrLog;->read(Ljava/io/File;I)[B

    move-result-object v1

    if-eqz v1, :cond_3c

    .line 277
    invoke-static {v1}, Lcom/prr/PrrLog;->hex([B)Ljava/lang/String;

    move-result-object v3

    .line 278
    invoke-static {v0, v3}, Lcom/prr/PrrLog;->addSecret(Ljava/util/List;Ljava/lang/String;)V

    .line 279
    sget-object v4, Ljava/util/Locale;->US:Ljava/util/Locale;

    invoke-virtual {v3, v4}, Ljava/lang/String;->toUpperCase(Ljava/util/Locale;)Ljava/lang/String;

    move-result-object v3

    invoke-static {v0, v3}, Lcom/prr/PrrLog;->addSecret(Ljava/util/List;Ljava/lang/String;)V

    const/4 v3, 0x2

    .line 281
    :try_start_33
    invoke-static {v1, v3}, Landroid/util/Base64;->encodeToString([BI)Ljava/lang/String;

    move-result-object v1

    invoke-static {v0, v1}, Lcom/prr/PrrLog;->addSecret(Ljava/util/List;Ljava/lang/String;)V
    :try_end_3a
    .catchall {:try_start_33 .. :try_end_3a} :catchall_3b

    goto :goto_3c

    :catchall_3b
    nop

    .line 286
    :cond_3c
    :goto_3c
    const-string v1, "prr_att.dat"

    invoke-static {p0, v1}, Lcom/prr/PrrLog;->docFile(Landroid/app/Activity;Ljava/lang/String;)Ljava/io/File;

    move-result-object p0

    invoke-static {p0, v2}, Lcom/prr/PrrLog;->read(Ljava/io/File;I)[B

    move-result-object p0

    if-eqz p0, :cond_56

    .line 289
    :try_start_48
    new-instance v1, Ljava/lang/String;

    const-string v2, "UTF-8"

    invoke-direct {v1, p0, v2}, Ljava/lang/String;-><init>([BLjava/lang/String;)V

    invoke-virtual {v1}, Ljava/lang/String;->trim()Ljava/lang/String;

    move-result-object p0

    invoke-static {v0, p0}, Lcom/prr/PrrLog;->addSecret(Ljava/util/List;Ljava/lang/String;)V
    :try_end_56
    .catch Ljava/io/IOException; {:try_start_48 .. :try_end_56} :catch_56

    :catch_56
    :cond_56
    const/4 p0, 0x0

    .line 294
    new-array p0, p0, [Ljava/lang/String;

    invoke-interface {v0, p0}, Ljava/util/List;->toArray([Ljava/lang/Object;)[Ljava/lang/Object;

    move-result-object p0

    check-cast p0, [Ljava/lang/String;

    invoke-static {p0}, Lcom/prr/PrrLog;->setSecrets([Ljava/lang/String;)V

    return-void
.end method

.method private static log(Ljava/lang/String;)V
    .registers 2

    .line 901
    :try_start_0
    const-string v0, "PRR"

    invoke-static {v0, p0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    :try_end_5
    .catchall {:try_start_0 .. :try_end_5} :catchall_5

    :catchall_5
    return-void
.end method

.method static logDir(Landroid/app/Activity;)Ljava/io/File;
    .registers 6

    const/4 v0, 0x0

    .line 209
    :try_start_1
    invoke-virtual {p0}, Landroid/app/Activity;->getExternalMediaDirs()[Ljava/io/File;

    move-result-object v1
    :try_end_5
    .catchall {:try_start_1 .. :try_end_5} :catchall_15

    const/4 v2, 0x0

    move-object v3, v0

    :goto_7
    if-eqz v1, :cond_17

    .line 210
    :try_start_9
    array-length v4, v1

    if-ge v2, v4, :cond_17

    if-nez v3, :cond_17

    .line 211
    aget-object v3, v1, v2
    :try_end_10
    .catchall {:try_start_9 .. :try_end_10} :catchall_13

    add-int/lit8 v2, v2, 0x1

    goto :goto_7

    :catchall_13
    nop

    goto :goto_17

    :catchall_15
    nop

    move-object v3, v0

    :cond_17
    :goto_17
    if-nez v3, :cond_1d

    .line 217
    invoke-virtual {p0, v0}, Landroid/app/Activity;->getExternalFilesDir(Ljava/lang/String;)Ljava/io/File;

    move-result-object v3

    :cond_1d
    if-nez v3, :cond_20

    return-object v0

    .line 222
    :cond_20
    new-instance p0, Ljava/io/File;

    const-string v1, "prr-log"

    invoke-direct {p0, v3, v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 223
    invoke-virtual {p0}, Ljava/io/File;->mkdirs()Z

    .line 224
    invoke-virtual {p0}, Ljava/io/File;->isDirectory()Z

    move-result v1

    if-eqz v1, :cond_31

    move-object v0, p0

    :cond_31
    return-object v0
.end method

.method static logOff(Landroid/app/Activity;)Z
    .registers 2

    .line 189
    const-string v0, "debug_menu_settings.dat"

    invoke-static {p0, v0}, Lcom/prr/PrrLog;->docFile(Landroid/app/Activity;Ljava/lang/String;)Ljava/io/File;

    move-result-object p0

    const/16 v0, 0x1000

    invoke-static {p0, v0}, Lcom/prr/PrrLog;->read(Ljava/io/File;I)[B

    move-result-object p0

    invoke-static {p0}, Lcom/prr/PrrLog;->logOffFlag([B)Z

    move-result p0

    return p0
.end method

.method static logOffFlag([B)Z
    .registers 5

    const/4 v0, 0x0

    if-eqz p0, :cond_2b

    .line 198
    array-length v1, p0

    const/16 v2, 0x18

    if-lt v1, v2, :cond_2b

    aget-byte v1, p0, v0

    const/16 v2, 0x52

    if-ne v1, v2, :cond_2b

    const/4 v1, 0x1

    aget-byte v3, p0, v1

    if-ne v3, v2, :cond_2b

    const/4 v2, 0x2

    aget-byte v2, p0, v2

    const/16 v3, 0x44

    if-ne v2, v3, :cond_2b

    const/4 v2, 0x3

    aget-byte v2, p0, v2

    const/16 v3, 0x4d

    if-eq v2, v3, :cond_22

    goto :goto_2b

    :cond_22
    const/16 v2, 0x14

    .line 201
    aget-byte p0, p0, v2

    and-int/lit8 p0, p0, 0x4

    if-eqz p0, :cond_2b

    const/4 v0, 0x1

    :cond_2b
    :goto_2b
    return v0
.end method

.method private static logcat([Ljava/lang/String;)Ljava/util/List;
    .registers 6
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "([",
            "Ljava/lang/String;",
            ")",
            "Ljava/util/List<",
            "Ljava/lang/String;",
            ">;"
        }
    .end annotation

    .line 584
    new-instance v0, Ljava/util/ArrayDeque;

    invoke-direct {v0}, Ljava/util/ArrayDeque;-><init>()V

    const/4 v1, 0x0

    .line 587
    :try_start_6
    invoke-static {}, Ljava/lang/Runtime;->getRuntime()Ljava/lang/Runtime;

    move-result-object v2

    invoke-virtual {v2, p0}, Ljava/lang/Runtime;->exec([Ljava/lang/String;)Ljava/lang/Process;

    move-result-object v1

    .line 588
    new-instance p0, Ljava/io/BufferedReader;

    new-instance v2, Ljava/io/InputStreamReader;

    invoke-virtual {v1}, Ljava/lang/Process;->getInputStream()Ljava/io/InputStream;

    move-result-object v3

    const-string v4, "UTF-8"

    invoke-direct {v2, v3, v4}, Ljava/io/InputStreamReader;-><init>(Ljava/io/InputStream;Ljava/lang/String;)V

    const/16 v3, 0x4000

    invoke-direct {p0, v2, v3}, Ljava/io/BufferedReader;-><init>(Ljava/io/Reader;I)V

    .line 590
    :goto_20
    invoke-virtual {p0}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;

    move-result-object v2

    if-eqz v2, :cond_39

    .line 591
    invoke-virtual {v0}, Ljava/util/ArrayDeque;->size()I

    move-result v3

    const/16 v4, 0x1388

    if-ne v3, v4, :cond_31

    .line 592
    invoke-virtual {v0}, Ljava/util/ArrayDeque;->removeFirst()Ljava/lang/Object;

    .line 594
    :cond_31
    invoke-static {v2}, Lcom/prr/PrrLog;->mask(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v0, v2}, Ljava/util/ArrayDeque;->addLast(Ljava/lang/Object;)V

    goto :goto_20

    .line 596
    :cond_39
    invoke-virtual {p0}, Ljava/io/BufferedReader;->close()V
    :try_end_3c
    .catchall {:try_start_6 .. :try_end_3c} :catchall_3f

    if-eqz v1, :cond_5b

    goto :goto_58

    :catchall_3f
    move-exception p0

    .line 598
    :try_start_40
    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    const-string v3, "# logcat failed: "

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    invoke-virtual {v0, p0}, Ljava/util/ArrayDeque;->addLast(Ljava/lang/Object;)V
    :try_end_56
    .catchall {:try_start_40 .. :try_end_56} :catchall_61

    if-eqz v1, :cond_5b

    .line 601
    :goto_58
    invoke-virtual {v1}, Ljava/lang/Process;->destroy()V

    .line 604
    :cond_5b
    new-instance p0, Ljava/util/ArrayList;

    invoke-direct {p0, v0}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V

    return-object p0

    :catchall_61
    move-exception p0

    if-eqz v1, :cond_67

    .line 601
    invoke-virtual {v1}, Ljava/lang/Process;->destroy()V

    .line 603
    :cond_67
    throw p0
.end method

.method public static mask(Ljava/lang/String;)Ljava/lang/String;
    .registers 5

    .line 314
    invoke-static {p0}, Lcom/prr/PrrLog;->messageStart(Ljava/lang/String;)I

    move-result v0

    if-nez v0, :cond_b

    .line 316
    invoke-static {p0}, Lcom/prr/PrrLog;->maskText(Ljava/lang/String;)Ljava/lang/String;

    move-result-object p0

    return-object p0

    .line 318
    :cond_b
    invoke-virtual {p0, v0}, Ljava/lang/String;->substring(I)Ljava/lang/String;

    move-result-object v1

    .line 319
    invoke-static {v1}, Lcom/prr/PrrLog;->maskText(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v2

    if-ne v2, v1, :cond_16

    goto :goto_2c

    .line 320
    :cond_16
    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    const/4 v3, 0x0

    invoke-virtual {p0, v3, v0}, Ljava/lang/String;->substring(II)Ljava/lang/String;

    move-result-object p0

    invoke-virtual {v1, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    :goto_2c
    return-object p0
.end method

.method static maskText(Ljava/lang/String;)Ljava/lang/String;
    .registers 7

    .line 367
    sget-object v0, Lcom/prr/PrrLog;->secrets:[Ljava/lang/String;

    array-length v1, v0

    const/4 v2, 0x0

    move-object v3, p0

    :goto_5
    if-ge v2, v1, :cond_18

    aget-object v4, v0, v2

    .line 368
    invoke-virtual {v3, v4}, Ljava/lang/String;->indexOf(Ljava/lang/String;)I

    move-result v5

    if-ltz v5, :cond_15

    .line 369
    const-string v5, "***"

    invoke-virtual {v3, v4, v5}, Ljava/lang/String;->replace(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)Ljava/lang/String;

    move-result-object v3

    :cond_15
    add-int/lit8 v2, v2, 0x1

    goto :goto_5

    :cond_18
    const/16 v0, 0x3a

    .line 372
    invoke-virtual {v3, v0}, Ljava/lang/String;->indexOf(I)I

    move-result v1

    if-gez v1, :cond_31

    const/16 v1, 0x3d

    invoke-virtual {v3, v1}, Ljava/lang/String;->indexOf(I)I

    move-result v1

    if-gez v1, :cond_31

    const/16 v1, 0x2e

    invoke-virtual {v3, v1}, Ljava/lang/String;->indexOf(I)I

    move-result v1

    if-gez v1, :cond_31

    return-object v3

    .line 375
    :cond_31
    sget-object v1, Lcom/prr/PrrLog;->AUTH:Ljava/util/regex/Pattern;

    invoke-virtual {v1, v3}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v1

    const-string v2, "$1***"

    invoke-virtual {v1, v2}, Ljava/util/regex/Matcher;->replaceAll(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    .line 376
    sget-object v3, Lcom/prr/PrrLog;->KEYED:Ljava/util/regex/Pattern;

    invoke-virtual {v3, v1}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v1

    invoke-virtual {v1, v2}, Ljava/util/regex/Matcher;->replaceAll(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    .line 377
    sget-object v3, Lcom/prr/PrrLog;->UID:Ljava/util/regex/Pattern;

    invoke-virtual {v3, v1}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v1

    invoke-virtual {v1, v2}, Ljava/util/regex/Matcher;->replaceAll(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    .line 378
    sget-object v2, Lcom/prr/PrrLog;->IPV4:Ljava/util/regex/Pattern;

    invoke-virtual {v2, v1}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v1

    const-string v2, "x.x.x.x"

    invoke-virtual {v1, v2}, Ljava/util/regex/Matcher;->replaceAll(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    .line 379
    invoke-virtual {v1, v0}, Ljava/lang/String;->indexOf(I)I

    move-result v0

    if-ltz v0, :cond_98

    .line 380
    sget-object v0, Lcom/prr/PrrLog;->IPV6:Ljava/util/regex/Pattern;

    invoke-virtual {v0, v1}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v0

    const/4 v2, 0x0

    .line 382
    :cond_6a
    :goto_6a
    invoke-virtual {v0}, Ljava/util/regex/Matcher;->find()Z

    move-result v3

    if-eqz v3, :cond_8f

    .line 383
    invoke-virtual {v0}, Ljava/util/regex/Matcher;->group()Ljava/lang/String;

    move-result-object v3

    .line 384
    const-string v4, "::"

    invoke-virtual {v3, v4}, Ljava/lang/String;->indexOf(Ljava/lang/String;)I

    move-result v4

    if-gez v4, :cond_82

    invoke-static {v3}, Lcom/prr/PrrLog;->hasHexLetter(Ljava/lang/String;)Z

    move-result v3

    if-eqz v3, :cond_6a

    :cond_82
    if-nez v2, :cond_89

    .line 386
    new-instance v2, Ljava/lang/StringBuffer;

    invoke-direct {v2}, Ljava/lang/StringBuffer;-><init>()V

    .line 388
    :cond_89
    const-string v3, "x:x:x:x"

    invoke-virtual {v0, v2, v3}, Ljava/util/regex/Matcher;->appendReplacement(Ljava/lang/StringBuffer;Ljava/lang/String;)Ljava/util/regex/Matcher;

    goto :goto_6a

    :cond_8f
    if-eqz v2, :cond_98

    .line 392
    invoke-virtual {v0, v2}, Ljava/util/regex/Matcher;->appendTail(Ljava/lang/StringBuffer;)Ljava/lang/StringBuffer;

    .line 393
    invoke-virtual {v2}, Ljava/lang/StringBuffer;->toString()Ljava/lang/String;

    move-result-object v1

    .line 396
    :cond_98
    invoke-virtual {v1, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :cond_9f

    goto :goto_a0

    :cond_9f
    move-object p0, v1

    :goto_a0
    return-object p0
.end method

.method static messageStart(Ljava/lang/String;)I
    .registers 11

    .line 328
    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result v0

    const/16 v1, 0x19

    const/4 v2, 0x0

    if-lt v0, v1, :cond_ad

    const/4 v1, 0x2

    .line 329
    invoke-virtual {p0, v1}, Ljava/lang/String;->charAt(I)C

    move-result v3

    const/16 v4, 0x2d

    if-ne v3, v4, :cond_ad

    const/4 v3, 0x5

    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v3

    const/16 v4, 0x20

    if-ne v3, v4, :cond_ad

    const/16 v3, 0x8

    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v3

    const/16 v5, 0x3a

    if-ne v3, v5, :cond_ad

    const/16 v3, 0xb

    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v3

    if-ne v3, v5, :cond_ad

    const/16 v3, 0xe

    .line 330
    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v3

    const/16 v5, 0x2e

    if-eq v3, v5, :cond_39

    goto/16 :goto_ad

    :cond_39
    const/16 v3, 0xd

    .line 333
    new-array v5, v3, [I

    fill-array-data v5, :array_ae

    const/4 v6, 0x0

    :goto_41
    const/16 v7, 0x39

    const/16 v8, 0x30

    if-ge v6, v3, :cond_56

    .line 334
    aget v9, v5, v6

    .line 335
    invoke-virtual {p0, v9}, Ljava/lang/String;->charAt(I)C

    move-result v9

    if-lt v9, v8, :cond_55

    if-le v9, v7, :cond_52

    goto :goto_55

    :cond_52
    add-int/lit8 v6, v6, 0x1

    goto :goto_41

    :cond_55
    :goto_55
    return v2

    :cond_56
    const/16 v3, 0x12

    const/4 v5, 0x0

    :goto_59
    if-ge v5, v1, :cond_82

    move v6, v3

    :goto_5c
    if-ge v6, v0, :cond_67

    .line 343
    invoke-virtual {p0, v6}, Ljava/lang/String;->charAt(I)C

    move-result v9

    if-ne v9, v4, :cond_67

    add-int/lit8 v6, v6, 0x1

    goto :goto_5c

    :cond_67
    if-ne v6, v3, :cond_6a

    return v2

    :cond_6a
    move v3, v6

    :goto_6b
    if-ge v3, v0, :cond_7c

    .line 350
    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v9

    if-lt v9, v8, :cond_7c

    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v9

    if-gt v9, v7, :cond_7c

    add-int/lit8 v3, v3, 0x1

    goto :goto_6b

    :cond_7c
    if-ne v3, v6, :cond_7f

    return v2

    :cond_7f
    add-int/lit8 v5, v5, 0x1

    goto :goto_59

    :cond_82
    add-int/lit8 v5, v3, 0x3

    if-gt v5, v0, :cond_ad

    .line 357
    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v0

    if-ne v0, v4, :cond_ad

    add-int/lit8 v0, v3, 0x1

    invoke-virtual {p0, v0}, Ljava/lang/String;->charAt(I)C

    move-result v0

    const-string v6, "VDIWEFA"

    invoke-virtual {v6, v0}, Ljava/lang/String;->indexOf(I)I

    move-result v0

    if-ltz v0, :cond_ad

    add-int/2addr v3, v1

    invoke-virtual {p0, v3}, Ljava/lang/String;->charAt(I)C

    move-result v0

    if-eq v0, v4, :cond_a2

    goto :goto_ad

    .line 360
    :cond_a2
    const-string v0, ": "

    invoke-virtual {p0, v0, v5}, Ljava/lang/String;->indexOf(Ljava/lang/String;I)I

    move-result p0

    if-gez p0, :cond_ab

    goto :goto_ad

    :cond_ab
    add-int/lit8 v2, p0, 0x2

    :cond_ad
    :goto_ad
    return v2

    :array_ae
    .array-data 4
        0x0
        0x1
        0x3
        0x4
        0x6
        0x7
        0x9
        0xa
        0xc
        0xd
        0xf
        0x10
        0x11
    .end array-data
.end method

.method static prune(Ljava/io/File;)V
    .registers 9

    .line 756
    invoke-virtual {p0}, Ljava/io/File;->list()[Ljava/lang/String;

    move-result-object v0

    if-nez v0, :cond_7

    return-void

    .line 760
    :cond_7
    new-instance v1, Ljava/util/ArrayList;

    invoke-direct {v1}, Ljava/util/ArrayList;-><init>()V

    .line 761
    array-length v2, v0

    const/4 v3, 0x0

    const/4 v4, 0x0

    :goto_f
    if-ge v4, v2, :cond_40

    aget-object v5, v0, v4

    .line 762
    const-string v6, "rr3-crash-"

    invoke-virtual {v5, v6}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z

    move-result v7

    if-eqz v7, :cond_27

    const-string v7, ".zip"

    invoke-virtual {v5, v7}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z

    move-result v7

    if-eqz v7, :cond_27

    .line 763
    invoke-interface {v1, v5}, Ljava/util/List;->add(Ljava/lang/Object;)Z

    goto :goto_3d

    .line 764
    :cond_27
    invoke-virtual {v5, v6}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z

    move-result v6

    if-eqz v6, :cond_3d

    const-string v6, ".tmp"

    invoke-virtual {v5, v6}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z

    move-result v6

    if-eqz v6, :cond_3d

    .line 765
    new-instance v6, Ljava/io/File;

    invoke-direct {v6, p0, v5}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {v6}, Ljava/io/File;->delete()Z

    :cond_3d
    :goto_3d
    add-int/lit8 v4, v4, 0x1

    goto :goto_f

    .line 768
    :cond_40
    new-array v0, v3, [Ljava/lang/String;

    invoke-interface {v1, v0}, Ljava/util/List;->toArray([Ljava/lang/Object;)[Ljava/lang/Object;

    move-result-object v0

    check-cast v0, [Ljava/lang/String;

    .line 769
    invoke-static {v0}, Ljava/util/Arrays;->sort([Ljava/lang/Object;)V

    .line 770
    :goto_4b
    array-length v1, v0

    add-int/lit8 v1, v1, -0x5

    if-ge v3, v1, :cond_5d

    .line 771
    new-instance v1, Ljava/io/File;

    aget-object v2, v0, v3

    invoke-direct {v1, p0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {v1}, Ljava/io/File;->delete()Z

    add-int/lit8 v3, v3, 0x1

    goto :goto_4b

    :cond_5d
    return-void
.end method

.method private static read(Ljava/io/File;I)[B
    .registers 8

    const/4 v0, 0x0

    if-eqz p0, :cond_46

    .line 247
    invoke-virtual {p0}, Ljava/io/File;->length()J

    move-result-wide v1

    const-wide/16 v3, 0x0

    cmp-long v5, v1, v3

    if-lez v5, :cond_46

    invoke-virtual {p0}, Ljava/io/File;->length()J

    move-result-wide v1

    int-to-long v3, p1

    cmp-long p1, v1, v3

    if-lez p1, :cond_17

    goto :goto_46

    .line 250
    :cond_17
    :try_start_17
    new-instance p1, Ljava/io/FileInputStream;

    invoke-direct {p1, p0}, Ljava/io/FileInputStream;-><init>(Ljava/io/File;)V
    :try_end_1c
    .catch Ljava/io/IOException; {:try_start_17 .. :try_end_1c} :catch_46

    .line 251
    :try_start_1c
    invoke-virtual {p0}, Ljava/io/File;->length()J

    move-result-wide v1

    long-to-int p0, v1

    new-array v1, p0, [B

    const/4 v2, 0x0

    :goto_24
    if-ge v2, p0, :cond_31

    sub-int v3, p0, v2

    .line 254
    invoke-virtual {p1, v1, v2, v3}, Ljava/io/InputStream;->read([BII)I

    move-result v3

    if-gez v3, :cond_2f

    goto :goto_31

    :cond_2f
    add-int/2addr v2, v3

    goto :goto_24

    :cond_31
    :goto_31
    if-ne v2, p0, :cond_34

    goto :goto_38

    .line 260
    :cond_34
    invoke-static {v1, v2}, Ljava/util/Arrays;->copyOf([BI)[B

    move-result-object v1
    :try_end_38
    .catchall {:try_start_1c .. :try_end_38} :catchall_3c

    .line 261
    :goto_38
    :try_start_38
    invoke-virtual {p1}, Ljava/io/InputStream;->close()V
    :try_end_3b
    .catch Ljava/io/IOException; {:try_start_38 .. :try_end_3b} :catch_46

    return-object v1

    :catchall_3c
    move-exception p0

    .line 250
    :try_start_3d
    invoke-virtual {p1}, Ljava/io/InputStream;->close()V
    :try_end_40
    .catchall {:try_start_3d .. :try_end_40} :catchall_41

    goto :goto_45

    :catchall_41
    move-exception p1

    :try_start_42
    invoke-virtual {p0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_45
    throw p0
    :try_end_46
    .catch Ljava/io/IOException; {:try_start_42 .. :try_end_46} :catch_46

    :catch_46
    :cond_46
    :goto_46
    return-object v0
.end method

.method static reasonName(I)Ljava/lang/String;
    .registers 4

    .line 490
    new-instance v0, Ljava/lang/StringBuilder;

    invoke-direct {v0}, Ljava/lang/StringBuilder;-><init>()V

    if-ltz p0, :cond_f

    sget-object v1, Lcom/prr/PrrLog;->REASONS:[Ljava/lang/String;

    array-length v2, v1

    if-ge p0, v2, :cond_f

    aget-object v1, v1, p0

    goto :goto_1e

    :cond_f
    new-instance v1, Ljava/lang/StringBuilder;

    const-string v2, "REASON_"

    invoke-direct {v1, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v1, p0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v1

    :goto_1e
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v0

    const-string v1, " ("

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v0

    invoke-virtual {v0, p0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object p0

    const-string v0, ")"

    invoke-virtual {p0, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    return-object p0
.end method

.method private static reportExits(Landroid/app/Activity;Ljava/io/File;)Ljava/lang/String;
    .registers 15
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/lang/Exception;
        }
    .end annotation

    .line 504
    const-string v0, "prr_log.dat"

    invoke-static {p0, v0}, Lcom/prr/PrrLog;->docFile(Landroid/app/Activity;Ljava/lang/String;)Ljava/io/File;

    move-result-object v0

    if-nez v0, :cond_f

    .line 506
    new-instance v0, Ljava/io/File;

    const-string v1, ".prr_log.dat"

    invoke-direct {v0, p1, v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    :cond_f
    const/16 v1, 0x1000

    .line 509
    invoke-static {v0, v1}, Lcom/prr/PrrLog;->read(Ljava/io/File;I)[B

    move-result-object v1

    if-eqz v1, :cond_1f

    .line 511
    new-instance v2, Ljava/lang/String;

    const-string v3, "UTF-8"

    invoke-direct {v2, v1, v3}, Ljava/lang/String;-><init>([BLjava/lang/String;)V

    goto :goto_21

    .line 510
    :cond_1f
    const-string v2, ""

    .line 513
    :goto_21
    sget v1, Landroid/os/Build$VERSION;->SDK_INT:I

    const/16 v3, 0x1e

    if-ge v1, v3, :cond_2c

    .line 514
    invoke-static {p0, p1, v0, v2}, Lcom/prr/PrrLog;->reportOld(Landroid/app/Activity;Ljava/io/File;Ljava/io/File;Ljava/lang/String;)Ljava/lang/String;

    move-result-object p0

    return-object p0

    .line 517
    :cond_2c
    const-string v1, "(?m)^t=(\\d+)$"

    invoke-static {v1}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v1

    invoke-virtual {v1, v2}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v1

    .line 518
    invoke-virtual {v1}, Ljava/util/regex/Matcher;->find()Z

    move-result v2

    if-eqz v2, :cond_46

    const/4 v2, 0x1

    .line 519
    invoke-virtual {v1, v2}, Ljava/util/regex/Matcher;->group(I)Ljava/lang/String;

    move-result-object v1

    invoke-static {v1}, Ljava/lang/Long;->parseLong(Ljava/lang/String;)J

    move-result-wide v1

    goto :goto_48

    :cond_46
    const-wide/16 v1, 0x0

    .line 521
    :goto_48
    const-string v3, "activity"

    invoke-virtual {p0, v3}, Landroid/app/Activity;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;

    move-result-object v3

    check-cast v3, Landroid/app/ActivityManager;

    .line 522
    invoke-virtual {p0}, Landroid/app/Activity;->getPackageName()Ljava/lang/String;

    move-result-object v4

    const/16 v5, 0x10

    const/4 v6, 0x0

    invoke-virtual {v3, v4, v6, v5}, Landroid/app/ActivityManager;->getHistoricalProcessExitReasons(Ljava/lang/String;II)Ljava/util/List;

    move-result-object v3

    .line 523
    new-instance v4, Ljava/lang/StringBuilder;

    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V

    .line 526
    invoke-interface {v3}, Ljava/util/List;->iterator()Ljava/util/Iterator;

    move-result-object v3

    move-wide v7, v1

    :cond_65
    :goto_65
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z

    move-result v5

    if-eqz v5, :cond_11b

    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;

    move-result-object v5

    check-cast v5, Landroid/app/ApplicationExitInfo;

    .line 527
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getTimestamp()J

    move-result-wide v9

    cmp-long v11, v9, v1

    if-gtz v11, :cond_7a

    goto :goto_65

    .line 530
    :cond_7a
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getTimestamp()J

    move-result-wide v9

    invoke-static {v7, v8, v9, v10}, Ljava/lang/Math;->max(JJ)J

    move-result-wide v7

    .line 531
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getProcessName()Ljava/lang/String;

    move-result-object v9

    .line 532
    const-string v10, "# earlier exit: "

    invoke-virtual {v4, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getTimestamp()J

    move-result-wide v11

    invoke-static {v11, v12}, Lcom/prr/PrrLog;->when(J)Ljava/lang/String;

    move-result-object v11

    invoke-virtual {v10, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    const-string v11, ", "

    invoke-virtual {v10, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    .line 533
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v12

    invoke-static {v12}, Lcom/prr/PrrLog;->reasonName(I)Ljava/lang/String;

    move-result-object v12

    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    const-string v12, ", pid "

    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getPid()I

    move-result v12

    invoke-virtual {v10, v12}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    if-eqz v9, :cond_cc

    .line 534
    invoke-virtual {p0}, Landroid/app/Activity;->getPackageName()Ljava/lang/String;

    move-result-object v10

    invoke-virtual {v9, v10}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v10

    if-nez v10, :cond_cc

    .line 535
    const-string v10, ", process "

    invoke-virtual {v4, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v10, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    .line 537
    :cond_cc
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getDescription()Ljava/lang/String;

    move-result-object v10

    if-eqz v10, :cond_e1

    .line 538
    invoke-virtual {v4, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v10

    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getDescription()Ljava/lang/String;

    move-result-object v11

    invoke-static {v11}, Lcom/prr/PrrLog;->mask(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v11

    invoke-virtual {v10, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :cond_e1
    const/16 v10, 0xa

    .line 540
    invoke-virtual {v4, v10}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    .line 541
    invoke-virtual {v5}, Landroid/app/ApplicationExitInfo;->getReason()I

    move-result v11

    invoke-static {v11}, Lcom/prr/PrrLog;->reported(I)Z

    move-result v11

    if-eqz v11, :cond_65

    if-eqz v9, :cond_fc

    invoke-virtual {p0}, Landroid/app/Activity;->getPackageName()Ljava/lang/String;

    move-result-object v11

    invoke-virtual {v9, v11}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v9

    if-eqz v9, :cond_65

    :cond_fc
    const/4 v9, 0x5

    if-ge v6, v9, :cond_65

    const/4 v9, 0x0

    .line 543
    invoke-static {p0, p1, v5, v9}, Lcom/prr/PrrLog;->crashZip(Landroid/app/Activity;Ljava/io/File;Landroid/app/ApplicationExitInfo;Ljava/util/List;)Ljava/io/File;

    move-result-object v5

    if-eqz v5, :cond_65

    add-int/lit8 v6, v6, 0x1

    .line 546
    const-string v9, "# crash report: "

    invoke-virtual {v4, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v9

    invoke-virtual {v5}, Ljava/io/File;->getName()Ljava/lang/String;

    move-result-object v5

    invoke-virtual {v9, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v5

    invoke-virtual {v5, v10}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    goto/16 :goto_65

    .line 550
    :cond_11b
    new-instance p0, Ljava/lang/StringBuilder;

    const-string v1, "t="

    invoke-direct {p0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {p0, v7, v8}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;

    move-result-object p0

    const-string v1, "\n"

    invoke-virtual {p0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    invoke-static {v0, p0}, Lcom/prr/PrrLog;->writeState(Ljava/io/File;Ljava/lang/String;)V

    .line 551
    invoke-static {p1}, Lcom/prr/PrrLog;->prune(Ljava/io/File;)V

    .line 552
    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    return-object p0
.end method

.method private static reportOld(Landroid/app/Activity;Ljava/io/File;Ljava/io/File;Ljava/lang/String;)Ljava/lang/String;
    .registers 8
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/lang/Exception;
        }
    .end annotation

    const/4 v0, 0x6

    .line 557
    new-array v0, v0, [Ljava/lang/String;

    const/4 v1, 0x0

    const-string v2, "logcat"

    aput-object v2, v0, v1

    const-string v1, "-d"

    const/4 v2, 0x1

    aput-object v1, v0, v2

    const/4 v1, 0x2

    const-string v3, "-v"

    aput-object v3, v0, v1

    const/4 v1, 0x3

    const-string v3, "threadtime"

    aput-object v3, v0, v1

    const/4 v1, 0x4

    const-string v3, "-b"

    aput-object v3, v0, v1

    const/4 v1, 0x5

    const-string v3, "crash"

    aput-object v3, v0, v1

    invoke-static {v0}, Lcom/prr/PrrLog;->logcat([Ljava/lang/String;)Ljava/util/List;

    move-result-object v0

    .line 558
    invoke-interface {v0}, Ljava/util/List;->isEmpty()Z

    move-result v1

    if-eqz v1, :cond_2e

    .line 559
    const-string p0, "# exits: Android 11+ only; no crash lines in the log buffer\n"

    return-object p0

    .line 561
    :cond_2e
    new-instance v1, Ljava/lang/StringBuilder;

    const-string v3, "c="

    invoke-direct {v1, v3}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-interface {v0}, Ljava/util/List;->size()I

    move-result v3

    sub-int/2addr v3, v2

    invoke-interface {v0, v3}, Ljava/util/List;->get(I)Ljava/lang/Object;

    move-result-object v2

    check-cast v2, Ljava/lang/String;

    invoke-virtual {v2}, Ljava/lang/String;->hashCode()I

    move-result v2

    invoke-static {v2}, Ljava/lang/Integer;->toHexString(I)Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v1

    .line 562
    invoke-virtual {p3, v1}, Ljava/lang/String;->indexOf(Ljava/lang/String;)I

    move-result p3

    if-ltz p3, :cond_59

    .line 563
    const-string p0, "# exits: Android 11+ only; crash lines already reported\n"

    return-object p0

    :cond_59
    const/4 p3, 0x0

    .line 565
    invoke-static {p0, p1, p3, v0}, Lcom/prr/PrrLog;->crashZip(Landroid/app/Activity;Ljava/io/File;Landroid/app/ApplicationExitInfo;Ljava/util/List;)Ljava/io/File;

    move-result-object p0

    .line 566
    new-instance p3, Ljava/lang/StringBuilder;

    invoke-direct {p3}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {p3, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p3

    const-string v0, "\n"

    invoke-virtual {p3, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p3

    invoke-virtual {p3}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p3

    invoke-static {p2, p3}, Lcom/prr/PrrLog;->writeState(Ljava/io/File;Ljava/lang/String;)V

    .line 567
    invoke-static {p1}, Lcom/prr/PrrLog;->prune(Ljava/io/File;)V

    if-nez p0, :cond_7c

    .line 568
    const-string p0, ""

    goto :goto_95

    :cond_7c
    new-instance p1, Ljava/lang/StringBuilder;

    const-string p2, "# crash report: "

    invoke-direct {p1, p2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {p0}, Ljava/io/File;->getName()Ljava/lang/String;

    move-result-object p0

    invoke-virtual {p1, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    const-string p1, " (from the crash log buffer)\n"

    invoke-virtual {p0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    :goto_95
    return-object p0
.end method

.method static reported(I)Z
    .registers 6

    .line 494
    sget-object v0, Lcom/prr/PrrLog;->REPORTED:[I

    array-length v1, v0

    const/4 v2, 0x0

    const/4 v3, 0x0

    :goto_5
    if-ge v3, v1, :cond_10

    aget v4, v0, v3

    if-ne v4, p0, :cond_d

    const/4 p0, 0x1

    return p0

    :cond_d
    add-int/lit8 v3, v3, 0x1

    goto :goto_5

    :cond_10
    return v2
.end method

.method static rotate(Ljava/io/File;)V
    .registers 7

    .line 228
    new-instance v0, Ljava/io/File;

    const-string v1, "rr3-log.2.txt"

    invoke-direct {v0, p0, v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {v0}, Ljava/io/File;->delete()Z

    const/4 v0, 0x1

    :goto_b
    if-ltz v0, :cond_50

    .line 230
    new-instance v1, Ljava/io/File;

    const-string v2, ".txt"

    const-string v3, "rr3-log."

    if-nez v0, :cond_18

    const-string v4, "rr3-log.txt"

    goto :goto_29

    :cond_18
    new-instance v4, Ljava/lang/StringBuilder;

    invoke-direct {v4, v3}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v4

    :goto_29
    invoke-direct {v1, p0, v4}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 231
    invoke-virtual {v1}, Ljava/io/File;->isFile()Z

    move-result v4

    if-eqz v4, :cond_4d

    .line 232
    new-instance v4, Ljava/io/File;

    new-instance v5, Ljava/lang/StringBuilder;

    invoke-direct {v5, v3}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    add-int/lit8 v3, v0, 0x1

    invoke-virtual {v5, v3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v3

    invoke-virtual {v3, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v2

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v2

    invoke-direct {v4, p0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {v1, v4}, Ljava/io/File;->renameTo(Ljava/io/File;)Z

    :cond_4d
    add-int/lit8 v0, v0, -0x1

    goto :goto_b

    :cond_50
    return-void
.end method

.method private static sessionLog(Ljava/io/File;I)Ljava/io/File;
    .registers 11

    const/4 v0, 0x0

    const/4 v1, 0x0

    const/4 v2, 0x0

    :goto_3
    const/4 v3, 0x3

    if-ge v2, v3, :cond_87

    .line 701
    new-instance v3, Ljava/io/File;

    if-nez v2, :cond_d

    const-string v4, "rr3-log.txt"

    goto :goto_22

    :cond_d
    new-instance v4, Ljava/lang/StringBuilder;

    const-string v5, "rr3-log."

    invoke-direct {v4, v5}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v2}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v4

    const-string v5, ".txt"

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v4

    :goto_22
    invoke-direct {v3, p0, v4}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 702
    invoke-virtual {v3}, Ljava/io/File;->isFile()Z

    move-result v4

    if-nez v4, :cond_2c

    goto :goto_83

    :cond_2c
    if-nez p1, :cond_3e

    if-eqz v0, :cond_3c

    .line 706
    invoke-virtual {v3}, Ljava/io/File;->lastModified()J

    move-result-wide v4

    invoke-virtual {v0}, Ljava/io/File;->lastModified()J

    move-result-wide v6

    cmp-long v8, v4, v6

    if-lez v8, :cond_83

    :cond_3c
    move-object v0, v3

    goto :goto_83

    :cond_3e
    const/16 v4, 0x100

    .line 711
    new-array v4, v4, [B

    .line 713
    :try_start_42
    new-instance v5, Ljava/io/FileInputStream;

    invoke-direct {v5, v3}, Ljava/io/FileInputStream;-><init>(Ljava/io/File;)V
    :try_end_47
    .catch Ljava/io/IOException; {:try_start_42 .. :try_end_47} :catch_83

    .line 714
    :try_start_47
    invoke-virtual {v5, v4}, Ljava/io/InputStream;->read([B)I

    move-result v6

    invoke-static {v1, v6}, Ljava/lang/Math;->max(II)I

    move-result v6
    :try_end_4f
    .catchall {:try_start_47 .. :try_end_4f} :catchall_79

    .line 715
    :try_start_4f
    invoke-virtual {v5}, Ljava/io/InputStream;->close()V

    .line 719
    new-instance v5, Ljava/lang/String;

    const-string v7, "UTF-8"

    invoke-direct {v5, v4, v1, v6, v7}, Ljava/lang/String;-><init>([BIILjava/lang/String;)V

    new-instance v4, Ljava/lang/StringBuilder;

    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V

    const-string v6, "\n# pid "

    invoke-virtual {v4, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4, p1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    move-result-object v4

    const-string v6, ","

    invoke-virtual {v4, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v4

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v4

    invoke-virtual {v5, v4}, Ljava/lang/String;->indexOf(Ljava/lang/String;)I

    move-result v4
    :try_end_76
    .catch Ljava/io/IOException; {:try_start_4f .. :try_end_76} :catch_83

    if-ltz v4, :cond_83

    return-object v3

    :catchall_79
    move-exception v3

    .line 713
    :try_start_7a
    invoke-virtual {v5}, Ljava/io/InputStream;->close()V
    :try_end_7d
    .catchall {:try_start_7a .. :try_end_7d} :catchall_7e

    goto :goto_82

    :catchall_7e
    move-exception v4

    :try_start_7f
    invoke-virtual {v3, v4}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_82
    throw v3
    :try_end_83
    .catch Ljava/io/IOException; {:try_start_7f .. :try_end_83} :catch_83

    :catch_83
    :cond_83
    :goto_83
    add-int/lit8 v2, v2, 0x1

    goto/16 :goto_3

    :cond_87
    return-object v0
.end method

.method static setSecrets([Ljava/lang/String;)V
    .registers 1

    .line 298
    sput-object p0, Lcom/prr/PrrLog;->secrets:[Ljava/lang/String;

    return-void
.end method

.method public static declared-synchronized start()V
    .registers 5

    const-class v0, Lcom/prr/PrrLog;

    monitor-enter v0

    .line 132
    :try_start_3
    sget-boolean v1, Lcom/prr/PrrLog;->started:Z
    :try_end_5
    .catchall {:try_start_3 .. :try_end_5} :catchall_21

    if-eqz v1, :cond_9

    .line 133
    monitor-exit v0

    return-void

    :cond_9
    const/4 v1, 0x1

    .line 135
    :try_start_a
    sput-boolean v1, Lcom/prr/PrrLog;->started:Z

    .line 136
    new-instance v2, Ljava/lang/Thread;

    new-instance v3, Lcom/prr/PrrLog;

    invoke-direct {v3}, Lcom/prr/PrrLog;-><init>()V

    const-string v4, "prr-log"

    invoke-direct {v2, v3, v4}, Ljava/lang/Thread;-><init>(Ljava/lang/Runnable;Ljava/lang/String;)V

    .line 137
    invoke-virtual {v2, v1}, Ljava/lang/Thread;->setDaemon(Z)V

    .line 138
    invoke-virtual {v2, v1}, Ljava/lang/Thread;->setPriority(I)V

    .line 139
    invoke-virtual {v2}, Ljava/lang/Thread;->start()V
    :try_end_21
    .catchall {:try_start_a .. :try_end_21} :catchall_21

    .line 143
    :catchall_21
    monitor-exit v0

    return-void
.end method

.method private static tail(Ljava/io/File;Ljava/io/OutputStream;)V
    .registers 8
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation

    const-string v0, "# (the first "

    .line 730
    new-instance v1, Ljava/io/RandomAccessFile;

    const-string v2, "r"

    invoke-direct {v1, p0, v2}, Ljava/io/RandomAccessFile;-><init>(Ljava/io/File;Ljava/lang/String;)V

    .line 731
    :try_start_9
    invoke-virtual {v1}, Ljava/io/RandomAccessFile;->length()J

    move-result-wide v2

    const-wide/32 v4, 0x80000

    cmp-long p0, v2, v4

    if-lez p0, :cond_34

    .line 733
    new-instance p0, Ljava/lang/StringBuilder;

    invoke-direct {p0, v0}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    sub-long/2addr v2, v4

    invoke-virtual {p0, v2, v3}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;

    move-result-object p0

    const-string v0, " bytes are left out)\n"

    invoke-virtual {p0, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object p0

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    const-string v0, "UTF-8"

    invoke-virtual {p0, v0}, Ljava/lang/String;->getBytes(Ljava/lang/String;)[B

    move-result-object p0

    invoke-virtual {p1, p0}, Ljava/io/OutputStream;->write([B)V

    .line 734
    invoke-virtual {v1, v2, v3}, Ljava/io/RandomAccessFile;->seek(J)V

    :cond_34
    const/16 p0, 0x4000

    .line 736
    new-array p0, p0, [B

    .line 738
    :goto_38
    invoke-virtual {v1, p0}, Ljava/io/RandomAccessFile;->read([B)I

    move-result v0

    if-lez v0, :cond_43

    const/4 v2, 0x0

    .line 739
    invoke-virtual {p1, p0, v2, v0}, Ljava/io/OutputStream;->write([BII)V
    :try_end_42
    .catchall {:try_start_9 .. :try_end_42} :catchall_47

    goto :goto_38

    .line 741
    :cond_43
    invoke-virtual {v1}, Ljava/io/RandomAccessFile;->close()V

    return-void

    :catchall_47
    move-exception p0

    .line 730
    :try_start_48
    invoke-virtual {v1}, Ljava/io/RandomAccessFile;->close()V
    :try_end_4b
    .catchall {:try_start_48 .. :try_end_4b} :catchall_4c

    goto :goto_50

    :catchall_4c
    move-exception p1

    invoke-virtual {p0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_50
    throw p0
.end method

.method private static toDownloads(Landroid/app/Activity;Ljava/io/File;)V
    .registers 13
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/lang/Exception;
        }
    .end annotation

    .line 778
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I

    const/16 v1, 0x1d

    if-ge v0, v1, :cond_7

    return-void

    .line 781
    :cond_7
    invoke-virtual {p0}, Landroid/app/Activity;->getContentResolver()Landroid/content/ContentResolver;

    move-result-object p0

    .line 782
    sget-object v0, Landroid/provider/MediaStore$Downloads;->EXTERNAL_CONTENT_URI:Landroid/net/Uri;

    .line 783
    new-instance v1, Landroid/content/ContentValues;

    invoke-direct {v1}, Landroid/content/ContentValues;-><init>()V

    .line 784
    invoke-virtual {p1}, Ljava/io/File;->getName()Ljava/lang/String;

    move-result-object v2

    const-string v3, "_display_name"

    invoke-virtual {v1, v3, v2}, Landroid/content/ContentValues;->put(Ljava/lang/String;Ljava/lang/String;)V

    .line 785
    const-string v2, "mime_type"

    const-string v4, "application/zip"

    invoke-virtual {v1, v2, v4}, Landroid/content/ContentValues;->put(Ljava/lang/String;Ljava/lang/String;)V

    .line 786
    const-string v2, "relative_path"

    const-string v4, "Download/RR3/"

    invoke-virtual {v1, v2, v4}, Landroid/content/ContentValues;->put(Ljava/lang/String;Ljava/lang/String;)V

    const/4 v8, 0x1

    .line 787
    invoke-static {v8}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;

    move-result-object v2

    const-string v5, "is_pending"

    invoke-virtual {v1, v5, v2}, Landroid/content/ContentValues;->put(Ljava/lang/String;Ljava/lang/Integer;)V

    .line 788
    invoke-virtual {p0, v0, v1}, Landroid/content/ContentResolver;->insert(Landroid/net/Uri;Landroid/content/ContentValues;)Landroid/net/Uri;

    move-result-object v1

    if-nez v1, :cond_3a

    return-void

    :cond_3a
    const/4 v9, 0x0

    .line 792
    :try_start_3b
    new-instance v2, Ljava/io/FileInputStream;

    invoke-direct {v2, p1}, Ljava/io/FileInputStream;-><init>(Ljava/io/File;)V
    :try_end_40
    .catch Ljava/lang/Exception; {:try_start_3b .. :try_end_40} :catch_b9

    :try_start_40
    invoke-virtual {p0, v1}, Landroid/content/ContentResolver;->openOutputStream(Landroid/net/Uri;)Ljava/io/OutputStream;

    move-result-object p1
    :try_end_44
    .catchall {:try_start_40 .. :try_end_44} :catchall_af

    const-wide v6, 0x7fffffffffffffffL

    .line 793
    :try_start_49
    invoke-static {v2, p1, v6, v7}, Lcom/prr/PrrLog;->copy(Ljava/io/InputStream;Ljava/io/OutputStream;J)V
    :try_end_4c
    .catchall {:try_start_49 .. :try_end_4c} :catchall_a3

    if-eqz p1, :cond_51

    .line 794
    :try_start_4e
    invoke-virtual {p1}, Ljava/io/OutputStream;->close()V
    :try_end_51
    .catchall {:try_start_4e .. :try_end_51} :catchall_af

    :cond_51
    :try_start_51
    invoke-virtual {v2}, Ljava/io/InputStream;->close()V
    :try_end_54
    .catch Ljava/lang/Exception; {:try_start_51 .. :try_end_54} :catch_b9

    .line 798
    new-instance p1, Landroid/content/ContentValues;

    invoke-direct {p1}, Landroid/content/ContentValues;-><init>()V

    const/4 v10, 0x0

    .line 799
    invoke-static {v10}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;

    move-result-object v2

    invoke-virtual {p1, v5, v2}, Landroid/content/ContentValues;->put(Ljava/lang/String;Ljava/lang/Integer;)V

    .line 800
    invoke-virtual {p0, v1, p1, v9, v9}, Landroid/content/ContentResolver;->update(Landroid/net/Uri;Landroid/content/ContentValues;Ljava/lang/String;[Ljava/lang/String;)I

    const/4 p1, 0x2

    .line 802
    new-array v1, p1, [Ljava/lang/String;

    const-string v2, "_id"

    aput-object v2, v1, v10

    aput-object v3, v1, v8

    new-array v6, p1, [Ljava/lang/String;

    aput-object v4, v6, v10

    const-string p1, "rr3-crash-%"

    aput-object p1, v6, v8

    const-string v7, "_display_name DESC"

    const-string v5, "relative_path=? AND _display_name LIKE ?"

    move-object v2, p0

    move-object v3, v0

    move-object v4, v1

    invoke-virtual/range {v2 .. v7}, Landroid/content/ContentResolver;->query(Landroid/net/Uri;[Ljava/lang/String;Ljava/lang/String;[Ljava/lang/String;Ljava/lang/String;)Landroid/database/Cursor;

    move-result-object p1

    if-nez p1, :cond_83

    return-void

    :cond_83
    const/4 v1, 0x0

    .line 810
    :cond_84
    :goto_84
    :try_start_84
    invoke-interface {p1}, Landroid/database/Cursor;->moveToNext()Z

    move-result v2

    if-eqz v2, :cond_9a

    add-int/2addr v1, v8

    const/4 v2, 0x3

    if-le v1, v2, :cond_84

    .line 812
    invoke-interface {p1, v10}, Landroid/database/Cursor;->getLong(I)J

    move-result-wide v2

    invoke-static {v0, v2, v3}, Landroid/content/ContentUris;->withAppendedId(Landroid/net/Uri;J)Landroid/net/Uri;

    move-result-object v2

    invoke-virtual {p0, v2, v9, v9}, Landroid/content/ContentResolver;->delete(Landroid/net/Uri;Ljava/lang/String;[Ljava/lang/String;)I
    :try_end_99
    .catchall {:try_start_84 .. :try_end_99} :catchall_9e

    goto :goto_84

    .line 816
    :cond_9a
    invoke-interface {p1}, Landroid/database/Cursor;->close()V

    return-void

    :catchall_9e
    move-exception p0

    invoke-interface {p1}, Landroid/database/Cursor;->close()V

    .line 817
    throw p0

    :catchall_a3
    move-exception v0

    if-eqz p1, :cond_ae

    .line 792
    :try_start_a6
    invoke-virtual {p1}, Ljava/io/OutputStream;->close()V
    :try_end_a9
    .catchall {:try_start_a6 .. :try_end_a9} :catchall_aa

    goto :goto_ae

    :catchall_aa
    move-exception p1

    :try_start_ab
    invoke-virtual {v0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :cond_ae
    :goto_ae
    throw v0
    :try_end_af
    .catchall {:try_start_ab .. :try_end_af} :catchall_af

    :catchall_af
    move-exception p1

    :try_start_b0
    invoke-virtual {v2}, Ljava/io/InputStream;->close()V
    :try_end_b3
    .catchall {:try_start_b0 .. :try_end_b3} :catchall_b4

    goto :goto_b8

    :catchall_b4
    move-exception v0

    :try_start_b5
    invoke-virtual {p1, v0}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_b8
    throw p1
    :try_end_b9
    .catch Ljava/lang/Exception; {:try_start_b5 .. :try_end_b9} :catch_b9

    :catch_b9
    move-exception p1

    .line 795
    invoke-virtual {p0, v1, v9, v9}, Landroid/content/ContentResolver;->delete(Landroid/net/Uri;Ljava/lang/String;[Ljava/lang/String;)I

    .line 796
    throw p1
.end method

.method static when(J)Ljava/lang/String;
    .registers 5

    .line 484
    new-instance v0, Ljava/text/SimpleDateFormat;

    const-string v1, "yyyy-MM-dd HH:mm:ss Z"

    sget-object v2, Ljava/util/Locale;->US:Ljava/util/Locale;

    invoke-direct {v0, v1, v2}, Ljava/text/SimpleDateFormat;-><init>(Ljava/lang/String;Ljava/util/Locale;)V

    new-instance v1, Ljava/util/Date;

    invoke-direct {v1, p0, p1}, Ljava/util/Date;-><init>(J)V

    invoke-virtual {v0, v1}, Ljava/text/SimpleDateFormat;->format(Ljava/util/Date;)Ljava/lang/String;

    move-result-object p0

    return-object p0
.end method

.method private static work()V
    .registers 6
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/lang/Exception;
        }
    .end annotation

    const/4 v0, 0x0

    const/4 v1, 0x0

    :goto_2
    if-nez v0, :cond_17

    .line 157
    invoke-static {}, Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;

    move-result-object v0

    if-nez v0, :cond_14

    const/16 v2, 0x78

    if-lt v1, v2, :cond_f

    return-void

    :cond_f
    const-wide/16 v2, 0x3e8

    .line 162
    invoke-static {v2, v3}, Ljava/lang/Thread;->sleep(J)V

    :cond_14
    add-int/lit8 v1, v1, 0x1

    goto :goto_2

    .line 165
    :cond_17
    invoke-static {v0}, Lcom/prr/PrrLog;->logDir(Landroid/app/Activity;)Ljava/io/File;

    move-result-object v1

    if-nez v1, :cond_1e

    return-void

    .line 169
    :cond_1e
    invoke-static {v0}, Lcom/prr/PrrLog;->loadSecrets(Landroid/app/Activity;)V

    .line 170
    invoke-static {v0}, Lcom/prr/PrrLog;->logOff(Landroid/app/Activity;)Z

    move-result v2

    if-nez v2, :cond_2a

    .line 172
    invoke-static {v1}, Lcom/prr/PrrLog;->rotate(Ljava/io/File;)V

    .line 176
    :cond_2a
    :try_start_2a
    invoke-static {v0, v1}, Lcom/prr/PrrLog;->reportExits(Landroid/app/Activity;Ljava/io/File;)Ljava/lang/String;

    move-result-object v3
    :try_end_2e
    .catchall {:try_start_2a .. :try_end_2e} :catchall_2f

    goto :goto_45

    :catchall_2f
    move-exception v3

    .line 178
    new-instance v4, Ljava/lang/StringBuilder;

    const-string v5, "# exits: not read ("

    invoke-direct {v4, v5}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v4, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object v3

    const-string v4, ")\n"

    invoke-virtual {v3, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v3

    invoke-virtual {v3}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v3

    :goto_45
    if-eqz v2, :cond_4d

    .line 181
    const-string v0, "log: off (debug menu PRR > Log); crash reports only"

    invoke-static {v0}, Lcom/prr/PrrLog;->log(Ljava/lang/String;)V

    return-void

    .line 184
    :cond_4d
    invoke-static {v0, v1, v3}, Lcom/prr/PrrLog;->live(Landroid/app/Activity;Ljava/io/File;Ljava/lang/String;)V

    return-void
.end method

.method private static writeState(Ljava/io/File;Ljava/lang/String;)V
    .registers 5

    .line 572
    new-instance v0, Ljava/io/File;

    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {p0}, Ljava/io/File;->getPath()Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v1

    const-string v2, ".tmp"

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v1

    invoke-direct {v0, v1}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    .line 573
    :try_start_1c
    new-instance v1, Ljava/io/FileOutputStream;

    invoke-direct {v1, v0}, Ljava/io/FileOutputStream;-><init>(Ljava/io/File;)V
    :try_end_21
    .catch Ljava/io/IOException; {:try_start_1c .. :try_end_21} :catch_41

    .line 574
    :try_start_21
    const-string v2, "UTF-8"

    invoke-virtual {p1, v2}, Ljava/lang/String;->getBytes(Ljava/lang/String;)[B

    move-result-object p1

    invoke-virtual {v1, p1}, Ljava/io/OutputStream;->write([B)V
    :try_end_2a
    .catchall {:try_start_21 .. :try_end_2a} :catchall_37

    .line 575
    :try_start_2a
    invoke-virtual {v1}, Ljava/io/OutputStream;->close()V
    :try_end_2d
    .catch Ljava/io/IOException; {:try_start_2a .. :try_end_2d} :catch_41

    .line 578
    invoke-virtual {v0, p0}, Ljava/io/File;->renameTo(Ljava/io/File;)Z

    move-result p0

    if-nez p0, :cond_36

    .line 579
    invoke-virtual {v0}, Ljava/io/File;->delete()Z

    :cond_36
    return-void

    :catchall_37
    move-exception p0

    .line 573
    :try_start_38
    invoke-virtual {v1}, Ljava/io/OutputStream;->close()V
    :try_end_3b
    .catchall {:try_start_38 .. :try_end_3b} :catchall_3c

    goto :goto_40

    :catchall_3c
    move-exception p1

    :try_start_3d
    invoke-virtual {p0, p1}, Ljava/lang/Throwable;->addSuppressed(Ljava/lang/Throwable;)V

    :goto_40
    throw p0
    :try_end_41
    .catch Ljava/io/IOException; {:try_start_3d .. :try_end_41} :catch_41

    :catch_41
    return-void
.end method


# virtual methods
.method public run()V
    .registers 4

    .line 148
    :try_start_0
    invoke-static {}, Lcom/prr/PrrLog;->work()V
    :try_end_3
    .catchall {:try_start_0 .. :try_end_3} :catchall_4

    goto :goto_17

    :catchall_4
    move-exception v0

    .line 150
    new-instance v1, Ljava/lang/StringBuilder;

    const-string v2, "log stopped: "

    invoke-direct {v1, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    invoke-virtual {v1, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/Object;)Ljava/lang/StringBuilder;

    move-result-object v0

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    invoke-static {v0}, Lcom/prr/PrrLog;->log(Ljava/lang/String;)V

    :goto_17
    return-void
.end method
