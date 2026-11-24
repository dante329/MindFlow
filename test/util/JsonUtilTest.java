package util;

import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 轻量 JSON 解析工具单元测试
 *
 * <p>重点覆盖旧实现（split(",") / split(":")）会出错的边界场景。
 */
class JsonUtilTest {

    @Test
    void parseSimpleObject() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":\"马克思主义\",\"2\":\"政治经济学\"}");
        assertEquals(2, map.size());
        assertEquals("马克思主义", map.get("1"));
        assertEquals("政治经济学", map.get("2"));
    }

    @Test
    void valueContainingCommaShouldNotBeSplit() {
        // 旧实现会把 "A,B" 拆成两个键值对，导致判分错误
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":\"A,B\",\"2\":\"C\"}");
        assertEquals(2, map.size());
        assertEquals("A,B", map.get("1"));
        assertEquals("C", map.get("2"));
    }

    @Test
    void valueContainingColonShouldNotBeSplit() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":\"f(x): x>0\",\"2\":\"y\"}");
        assertEquals("f(x): x>0", map.get("1"));
        assertEquals("y", map.get("2"));
    }

    @Test
    void escapedQuoteInsideValueShouldBeHandled() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":\"他说\\\"好\\\"\",\"2\":\"b\"}");
        assertEquals("他说\"好\"", map.get("1"));
        assertEquals("b", map.get("2"));
    }

    @Test
    void unicodeEscapeShouldBeDecoded() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":\"\\u0041\\u0042\"}");
        assertEquals("AB", map.get("1"));
    }

    @Test
    void whitespaceAroundTokensShouldBeTolerated() {
        Map<String, String> map = JsonUtil.parseFlatObject("{ \"1\" : \"a\" , \"2\" : \"b\" }");
        assertEquals("a", map.get("1"));
        assertEquals("b", map.get("2"));
    }

    @Test
    void numericValueWithoutQuotesShouldBeRead() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"1\":2024,\"2\":\"x\"}");
        assertEquals("2024", map.get("1"));
        assertEquals("x", map.get("2"));
    }

    @Test
    void nonJsonTextShouldReturnEmptyMap() {
        assertTrue(JsonUtil.parseFlatObject("Object").isEmpty());
        assertTrue(JsonUtil.parseFlatObject("").isEmpty());
        assertTrue(JsonUtil.parseFlatObject(null).isEmpty());
        assertTrue(JsonUtil.parseFlatObject("[]").isEmpty());
    }

    @Test
    void malformedJsonShouldNotThrow() {
        assertDoesNotThrow(() -> JsonUtil.parseFlatObject("{\"1\":\"未闭合"));
        assertDoesNotThrow(() -> JsonUtil.parseFlatObject("{\"1\"}"));
        assertDoesNotThrow(() -> JsonUtil.parseFlatObject("{"));
    }

    @Test
    void countKeysShouldMatchParsedSize() {
        assertEquals(3, JsonUtil.countKeys("{\"1\":\"a\",\"2\":\"b\",\"3\":\"c\"}"));
        assertEquals(0, JsonUtil.countKeys("纯文本答案"));
        // 值为纯数字时不应被误计为键（旧实现会算成 2 个空）
        assertEquals(1, JsonUtil.countKeys("{\"1\":\"2024\"}"));
    }

    @Test
    void insertionOrderShouldBePreserved() {
        Map<String, String> map = JsonUtil.parseFlatObject("{\"2\":\"b\",\"1\":\"a\",\"10\":\"j\"}");
        assertEquals("[2, 1, 10]", map.keySet().toString());
    }
}
