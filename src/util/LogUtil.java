package util;

import java.io.PrintStream;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * 轻量日志工具（纯 JDK 实现，零外部依赖）
 *
 * <p>课程设计约束为「不使用框架」，因此不引入 SLF4J / Log4j / Logback 等日志框架，
 * 用本类统一替代散落在各处的 {@code System.out.println} 诊断输出。
 *
 * <p>特性：
 * <ul>
 *   <li>四个级别 DEBUG / INFO / WARN / ERROR，可通过系统属性
 *       {@code mindflow.log.level} 调整（默认 INFO，DEBUG 需显式开启）；</li>
 *   <li>业务输出走 {@code System.out}，日志走 {@code System.err}，互不干扰；</li>
 *   <li>线程安全：输出对象由 JVM 保证原子写出，方法内部再加锁保证整行不交错；</li>
 *   <li>可通过 {@code mindflow.log.enabled=false} 完全静默（答题界面更干净）。</li>
 * </ul>
 */
public final class LogUtil {

    public enum Level {
        DEBUG, INFO, WARN, ERROR
    }

    private static final DateTimeFormatter TIME_FMT =
            DateTimeFormatter.ofPattern("HH:mm:ss.SSS");

    private static final Object LOCK = new Object();

    private static volatile Level minLevel = parseLevel(System.getProperty("mindflow.log.level", "INFO"));
    private static volatile boolean enabled =
            !"false".equalsIgnoreCase(System.getProperty("mindflow.log.enabled", "true"));

    private LogUtil() {
    }

    private static Level parseLevel(String text) {
        try {
            return Level.valueOf(text.trim().toUpperCase());
        } catch (RuntimeException e) {
            return Level.INFO;
        }
    }

    public static void setLevel(Level level) {
        minLevel = level == null ? Level.INFO : level;
    }

    public static Level getLevel() {
        return minLevel;
    }

    public static void setEnabled(boolean value) {
        enabled = value;
    }

    public static void debug(String message, Object... args) {
        log(Level.DEBUG, message, null, args);
    }

    public static void info(String message, Object... args) {
        log(Level.INFO, message, null, args);
    }

    public static void warn(String message, Object... args) {
        log(Level.WARN, message, null, args);
    }

    public static void error(String message, Throwable cause, Object... args) {
        log(Level.ERROR, message, cause, args);
    }

    public static void error(String message, Object... args) {
        log(Level.ERROR, message, null, args);
    }

    // ==================== 内部实现 ====================

    private static void log(Level level, String message, Throwable cause, Object... args) {
        if (!enabled || level.ordinal() < minLevel.ordinal()) {
            return;
        }
        String text = format(message, args);
        String line = String.format("[%s] %-5s %s",
                LocalDateTime.now().format(TIME_FMT), level, text);

        PrintStream out = System.err;
        synchronized (LOCK) {
            out.println(line);
            if (cause != null && level == Level.ERROR) {
                cause.printStackTrace(out);
            }
        }
    }

    /**
     * 极简占位符格式化：{} 依次替换为参数
     */
    static String format(String message, Object... args) {
        if (message == null || args == null || args.length == 0) {
            return message == null ? "" : message;
        }
        StringBuilder sb = new StringBuilder(message.length() + 32);
        int argIndex = 0;
        for (int i = 0; i < message.length(); i++) {
            char c = message.charAt(i);
            if (c == '{' && i + 1 < message.length() && message.charAt(i + 1) == '}'
                    && argIndex < args.length) {
                sb.append(args[argIndex++]);
                i++;
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }
}
