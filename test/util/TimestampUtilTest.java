package util;

import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 时间戳解析工具单元测试
 *
 * <p>旧 DAO 用 {@code LocalDateTime.parse(text.replace(" ", "T"))} 解析，
 * 遇到带毫秒 / 纯日期 / 空串会直接抛异常导致整次查询失败，本测试锁定容错行为。
 */
class TimestampUtilTest {

    @Test
    void parseSqliteDefaultFormat() {
        LocalDateTime dt = TimestampUtil.parseDateTime("2026-11-23 14:30:05");
        assertNotNull(dt);
        assertEquals(2026, dt.getYear());
        assertEquals(11, dt.getMonthValue());
        assertEquals(23, dt.getDayOfMonth());
        assertEquals(14, dt.getHour());
        assertEquals(30, dt.getMinute());
        assertEquals(5, dt.getSecond());
    }

    @Test
    void parseIsoFormatWithT() {
        LocalDateTime dt = TimestampUtil.parseDateTime("2026-11-23T14:30:05");
        assertNotNull(dt);
        assertEquals(14, dt.getHour());
    }

    @Test
    void parseFormatWithMillis() {
        LocalDateTime dt = TimestampUtil.parseDateTime("2026-11-23 14:30:05.123");
        assertNotNull(dt);
        assertEquals(123000000, dt.getNano());
    }

    @Test
    void parseDateOnlyShouldReturnStartOfDay() {
        LocalDateTime dt = TimestampUtil.parseDateTime("2026-11-23");
        assertNotNull(dt);
        assertEquals(0, dt.getHour());
        assertEquals(0, dt.getMinute());
    }

    @Test
    void parseWithoutSeconds() {
        LocalDateTime dt = TimestampUtil.parseDateTime("2026-11-23 14:30");
        assertNotNull(dt);
        assertEquals(14, dt.getHour());
    }

    @Test
    void nullAndBlankShouldReturnNullInsteadOfThrowing() {
        assertNull(TimestampUtil.parseDateTime(null));
        assertNull(TimestampUtil.parseDateTime(""));
        assertNull(TimestampUtil.parseDateTime("   "));
    }

    @Test
    void garbageShouldReturnNullInsteadOfThrowing() {
        assertNull(TimestampUtil.parseDateTime("not-a-date"));
        assertNull(TimestampUtil.parseDateTime("2026-13-45 99:99:99"));
    }

    @Test
    void parseDateShouldHandleDateTimeText() {
        assertEquals(LocalDate.of(2026, 11, 23), TimestampUtil.parseDate("2026-11-23"));
        assertEquals(LocalDate.of(2026, 11, 23), TimestampUtil.parseDate("2026-11-23 08:00:00"));
        assertNull(TimestampUtil.parseDate(null));
        assertNull(TimestampUtil.parseDate("abc"));
    }

    @Test
    void formatShouldProduceSqliteCompatibleText() {
        LocalDateTime dt = LocalDateTime.of(2026, 11, 23, 9, 8, 7);
        assertEquals("2026-11-23 09:08:07", TimestampUtil.format(dt));
        assertNull(TimestampUtil.format(null));
    }

    @Test
    void formatThenParseShouldRoundTrip() {
        LocalDateTime original = LocalDateTime.of(2027, 1, 2, 3, 4, 5);
        assertEquals(original, TimestampUtil.parseDateTime(TimestampUtil.format(original)));
    }
}
