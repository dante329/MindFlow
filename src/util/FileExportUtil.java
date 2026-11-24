package util;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.regex.Pattern;

/**
 * 文件导出工具类
 * 支持将学习数据导出为文本/CSV格式
 *
 * <p>安全修复：
 * <ul>
 *   <li><b>CSV 公式注入（CSV Injection）</b>：以 {@code = + - @ TAB CR} 开头的单元格
 *       在 Excel / WPS 中会被当作公式执行（例如科目名被写成
 *       {@code =cmd|'/c calc'!A0}）。导出时对这类值前置单引号并做转义，使其只作为文本；</li>
 *   <li><b>文件名净化</b>：前缀中若混入 {@code ../} 或非法字符，可能把文件写到
 *       exports 目录之外（路径穿越）。现在统一白名单过滤；</li>
 *   <li>CSV 字段的标准转义（引号、逗号、换行）保持不变。</li>
 * </ul>
 */
public class FileExportUtil {

    private static final String EXPORT_DIR = "exports";
    private static final DateTimeFormatter FILE_NAME_FMT = DateTimeFormatter.ofPattern("yyyyMMdd_HHmmss");

    /** 文件名允许的字符：中文、字母、数字、下划线、中划线 */
    private static final Pattern SAFE_PREFIX = Pattern.compile("[^\\w\\u4e00-\\u9fa5-]+");

    /** Excel 会尝试解析为公式的前导字符 */
    private static final String FORMULA_PREFIXES = "=+-@\t\r";

    private FileExportUtil() {
        // 工具类不允许实例化
    }

    /**
     * 导出为 CSV 文件
     *
     * @param prefix  文件名前缀（会被净化）
     * @param headers 表头
     * @param rows    数据行
     * @return 导出文件的路径
     */
    public static String exportCsv(String prefix, String[] headers, List<String[]> rows) throws IOException {
        ensureExportDir();
        Path filePath = Paths.get(EXPORT_DIR, buildFileName(prefix, ".csv"));

        try (BufferedWriter writer = Files.newBufferedWriter(filePath, StandardCharsets.UTF_8)) {
            writer.write('\uFEFF'); // BOM，保证 Excel 正确识别 UTF-8
            writer.write(String.join(",", escapeCsvFields(headers)));
            writer.newLine();
            for (String[] row : rows) {
                writer.write(String.join(",", escapeCsvFields(row)));
                writer.newLine();
            }
        }

        return filePath.toString();
    }

    /**
     * 导出为纯文本报告
     *
     * @param prefix  文件名前缀（会被净化）
     * @param content 报告内容
     * @return 导出文件的路径
     */
    public static String exportText(String prefix, String content) throws IOException {
        ensureExportDir();
        Path filePath = Paths.get(EXPORT_DIR, buildFileName(prefix, ".txt"));
        Files.writeString(filePath, content, StandardCharsets.UTF_8);
        return filePath.toString();
    }

    // ==================== 内部实现 ====================

    /**
     * 生成安全文件名：净化前缀 + 时间戳 + 扩展名
     */
    static String buildFileName(String prefix, String extension) {
        String safe = sanitizePrefix(prefix);
        return safe + "_" + LocalDateTime.now().format(FILE_NAME_FMT) + extension;
    }

    /**
     * 净化文件名前缀，防止路径穿越与非法字符
     */
    static String sanitizePrefix(String prefix) {
        if (prefix == null || prefix.isBlank()) {
            return "export";
        }
        String cleaned = SAFE_PREFIX.matcher(prefix).replaceAll("_");
        // 去掉前导/尾随的点号与下划线，避免生成隐藏文件、".." 或 "_" 这类无意义名字
        cleaned = cleaned.replaceAll("^[._]+", "").replaceAll("[._]+$", "");
        if (cleaned.isBlank()) {
            return "export";
        }
        return cleaned.length() > 50 ? cleaned.substring(0, 50) : cleaned;
    }

    private static void ensureExportDir() throws IOException {
        Path dir = Paths.get(EXPORT_DIR);
        if (!Files.exists(dir)) {
            Files.createDirectories(dir);
        }
    }

    /**
     * CSV 字段转义 + 公式注入中和
     */
    static String[] escapeCsvFields(String[] fields) {
        String[] escaped = new String[fields.length];
        for (int i = 0; i < fields.length; i++) {
            escaped[i] = escapeCsvField(fields[i]);
        }
        return escaped;
    }

    private static String escapeCsvField(String field) {
        String value = neutralizeFormula(field != null ? field : "");
        if (value.contains(",") || value.contains("\"") || value.contains("\n") || value.contains("\r")) {
            value = "\"" + value.replace("\"", "\"\"") + "\"";
        }
        return value;
    }

    /**
     * 对以公式前导符开头的值加单引号前缀，使表格软件按纯文本处理
     */
    static String neutralizeFormula(String value) {
        if (value == null || value.isEmpty()) {
            return value == null ? "" : value;
        }
        char first = value.charAt(0);
        if (FORMULA_PREFIXES.indexOf(first) >= 0) {
            return "'" + value;
        }
        return value;
    }
}
