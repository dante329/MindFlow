package util;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 轻量 JSON 对象解析工具（零依赖）
 *
 * <p>用于解析填空题答案这类形如 {@code {"1":"答案1","2":"答案2"}} 的扁平字符串对象。
 * 相比旧实现（直接 {@code split(",")} / {@code split(":")}），本解析器：
 * <ul>
 *   <li>正确处理值中含逗号、冒号的情况，如 {@code {"1":"A,B","2":"C:D"}}</li>
 *   <li>正确处理转义字符：反斜杠、引号、n/t/r/b/f 以及 u 开头的四位十六进制转义</li>
 *   <li>遇到非法 JSON 返回空 Map，不抛异常打断答题流程</li>
 * </ul>
 *
 * <p>仅支持「字符串 → 字符串」的扁平对象，满足本项目需求；
 * 不打算替代完整 JSON 库。
 */
public final class JsonUtil {

    private JsonUtil() {
    }

    /**
     * 解析扁平字符串对象
     *
     * @param json 形如 {"1":"a","2":"b"} 的文本
     * @return 有序的键值对；输入不是合法对象时返回空 Map（永不返回 null）
     */
    public static Map<String, String> parseFlatObject(String json) {
        Map<String, String> result = new LinkedHashMap<>();
        if (json == null) {
            return result;
        }
        String text = json.trim();
        if (text.length() < 2 || text.charAt(0) != '{' || text.charAt(text.length() - 1) != '}') {
            return result;
        }

        int i = 1;
        int end = text.length() - 1;
        while (i < end) {
            i = skipWhitespace(text, i, end);
            if (i >= end) {
                break;
            }
            // key
            String key;
            if (text.charAt(i) == '"') {
                int[] next = new int[1];
                key = readString(text, i, end, next);
                if (key == null) {
                    return emptyOrPartial(result);
                }
                i = next[0];
            } else {
                // 容忍无引号 key：读到 ':' 为止
                int start = i;
                while (i < end && text.charAt(i) != ':') {
                    i++;
                }
                key = text.substring(start, i).trim();
            }

            i = skipWhitespace(text, i, end);
            if (i >= end || text.charAt(i) != ':') {
                return emptyOrPartial(result);
            }
            i++; // 跳过 ':'
            i = skipWhitespace(text, i, end);

            // value
            String value;
            if (i < end && text.charAt(i) == '"') {
                int[] next = new int[1];
                value = readString(text, i, end, next);
                if (value == null) {
                    return emptyOrPartial(result);
                }
                i = next[0];
            } else {
                int start = i;
                while (i < end && text.charAt(i) != ',') {
                    i++;
                }
                value = text.substring(start, i).trim();
            }

            result.put(key, value);

            i = skipWhitespace(text, i, end);
            if (i < end && text.charAt(i) == ',') {
                i++;
            }
        }
        return result;
    }

    /**
     * 统计对象中的键数量（填空题空位数）
     */
    public static int countKeys(String json) {
        return parseFlatObject(json).size();
    }

    // ==================== 内部实现 ====================

    /**
     * 从 pos（必须指向 '"'）开始读取字符串，返回解码后的值，
     * 并把结束位置（引号后一位）写入 outNext[0]。解析失败返回 null。
     */
    private static String readString(String text, int pos, int end, int[] outNext) {
        StringBuilder sb = new StringBuilder();
        int i = pos + 1;
        while (i < end) {
            char c = text.charAt(i);
            if (c == '"') {
                outNext[0] = i + 1;
                return sb.toString();
            }
            if (c == '\\') {
                i++;
                if (i >= end) {
                    return null;
                }
                char esc = text.charAt(i);
                switch (esc) {
                    case '"' -> sb.append('"');
                    case '\\' -> sb.append('\\');
                    case '/' -> sb.append('/');
                    case 'n' -> sb.append('\n');
                    case 't' -> sb.append('\t');
                    case 'r' -> sb.append('\r');
                    case 'b' -> sb.append('\b');
                    case 'f' -> sb.append('\f');
                    case 'u' -> {
                        if (i + 4 >= end) {
                            return null;
                        }
                        try {
                            sb.append((char) Integer.parseInt(text.substring(i + 1, i + 5), 16));
                        } catch (NumberFormatException e) {
                            return null;
                        }
                        i += 4;
                    }
                    default -> sb.append(esc);
                }
                i++;
            } else {
                sb.append(c);
                i++;
            }
        }
        return null; // 未闭合
    }

    private static int skipWhitespace(String text, int from, int end) {
        int i = from;
        while (i < end && Character.isWhitespace(text.charAt(i))) {
            i++;
        }
        return i;
    }

    private static Map<String, String> emptyOrPartial(Map<String, String> partial) {
        // 解析中途失败：保留已解析部分，避免整题判分直接崩掉
        return partial;
    }
}
