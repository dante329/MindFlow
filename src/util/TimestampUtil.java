package util;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

/**
 * 时间戳解析工具类
 *
 * <p>SQLite 中时间以 TEXT 存储（{@code datetime('now','localtime')} 产生
 * {@code yyyy-MM-dd HH:mm:ss}），历史代码使用 {@code replace(" ", "T")} +
 * {@code LocalDateTime.parse()} 解析，遇到带毫秒、带 T、或纯日期的值会直接抛
 * {@link DateTimeParseException} 导致整个查询失败。
 *
 * <p>本工具统一容错解析，解析失败时返回 {@code null} 而不是让上层崩溃。
 */
public final class TimestampUtil {

    private static final DateTimeFormatter[] DATETIME_FORMATS = {
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm"),
            DateTimeFormatter.ISO_LOCAL_DATE_TIME
    };

    /** 写库时使用的标准格式，与 SQLite datetime() 输出一致 */
    public static final DateTimeFormatter DB_FORMAT =
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    private TimestampUtil() {
    }

    /**
     * 容错解析日期时间字符串
     *
     * @param text 数据库中的时间文本
     * @return 解析结果；text 为空或无法解析时返回 null
     */
    public static LocalDateTime parseDateTime(String text) {
        if (text == null) {
            return null;
        }
        String value = text.trim();
        if (value.isEmpty()) {
            return null;
        }
        for (DateTimeFormatter fmt : DATETIME_FORMATS) {
            try {
                return LocalDateTime.parse(value, fmt);
            } catch (DateTimeParseException ignored) {
                // 尝试下一种格式
            }
        }
        // 纯日期（如 2027-12-25）按当天 00:00 处理
        try {
            return LocalDate.parse(value).atStartOfDay();
        } catch (DateTimeParseException ignored) {
            return null;
        }
    }

    /**
     * 容错解析日期字符串（plan_date / review_date 等）
     */
    public static LocalDate parseDate(String text) {
        if (text == null || text.trim().isEmpty()) {
            return null;
        }
        String value = text.trim();
        try {
            return LocalDate.parse(value.length() > 10 ? value.substring(0, 10) : value);
        } catch (DateTimeParseException e) {
            LocalDateTime dt = parseDateTime(value);
            return dt == null ? null : dt.toLocalDate();
        }
    }

    /**
     * LocalDateTime → 数据库文本
     */
    public static String format(LocalDateTime dateTime) {
        return dateTime == null ? null : dateTime.format(DB_FORMAT);
    }
}
