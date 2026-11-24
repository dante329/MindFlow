package util;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 文件导出工具单元测试
 *
 * <p>重点覆盖 CSV 公式注入防护与文件名净化（路径穿越）。
 */
class FileExportUtilTest {

    // ==================== CSV 公式注入 ====================

    @Test
    void formulaLeadingEqualsShouldBeNeutralized() {
        assertEquals("'=cmd|'/c calc'!A0",
                FileExportUtil.neutralizeFormula("=cmd|'/c calc'!A0"));
    }

    @Test
    void formulaLeadingPlusMinusAtShouldBeNeutralized() {
        assertEquals("'+1234", FileExportUtil.neutralizeFormula("+1234"));
        assertEquals("'-1234", FileExportUtil.neutralizeFormula("-1234"));
        assertEquals("'@SUM(A1)", FileExportUtil.neutralizeFormula("@SUM(A1)"));
    }

    @Test
    void normalTextShouldStayUntouched() {
        assertEquals("政治", FileExportUtil.neutralizeFormula("政治"));
        assertEquals("85.5%", FileExportUtil.neutralizeFormula("85.5%"));
        assertEquals("", FileExportUtil.neutralizeFormula(""));
        assertEquals("", FileExportUtil.neutralizeFormula(null));
    }

    @Test
    void escapeCsvFieldsShouldQuoteAndEscape() {
        String[] escaped = FileExportUtil.escapeCsvFields(
                new String[]{"含,逗号", "含\"引号\"", "=公式", null});
        assertEquals("\"含,逗号\"", escaped[0]);
        assertEquals("\"含\"\"引号\"\"\"", escaped[1]);
        // 公式被中和为 '=公式，本身不含逗号/引号，因此不需要再加双引号
        assertEquals("'=公式", escaped[2]);
        assertEquals("", escaped[3]);
    }

    @Test
    void exportCsvShouldQuoteFormulaCellWhenItAlsoContainsComma() {
        String[] escaped = FileExportUtil.escapeCsvFields(new String[]{"=1+1,cmd"});
        assertEquals("\"'=1+1,cmd\"", escaped[0]);
    }

    // ==================== 文件名净化 ====================

    @Test
    void chinesePrefixShouldBeKept() {
        assertEquals("学习统计", FileExportUtil.sanitizePrefix("学习统计"));
    }

    @Test
    void pathTraversalShouldBeStripped() {
        String safe = FileExportUtil.sanitizePrefix("../../etc/passwd");
        assertFalse(safe.contains(".."), "净化后不应包含 .. : " + safe);
        assertFalse(safe.contains("/"), "净化后不应包含路径分隔符: " + safe);
        assertFalse(safe.startsWith("."), "净化后不应以点开头: " + safe);
    }

    @Test
    void blankPrefixShouldFallbackToExport() {
        assertEquals("export", FileExportUtil.sanitizePrefix(null));
        assertEquals("export", FileExportUtil.sanitizePrefix("   "));
        assertEquals("export", FileExportUtil.sanitizePrefix("..."));
    }

    @Test
    void longPrefixShouldBeTruncated() {
        String safe = FileExportUtil.sanitizePrefix("a".repeat(200));
        assertTrue(safe.length() <= 50);
    }

    @Test
    void buildFileNameShouldContainTimestampAndExtension() {
        String name = FileExportUtil.buildFileName("学习统计", ".csv");
        assertTrue(name.startsWith("学习统计_"), name);
        assertTrue(name.endsWith(".csv"), name);
        assertTrue(name.matches("学习统计_\\d{8}_\\d{6}\\.csv"), name);
    }

    // ==================== 实际导出 ====================

    @Test
    void exportCsvShouldWriteBomHeadersAndRows() throws IOException {
        String path = FileExportUtil.exportCsv("单元测试", new String[]{"科目", "正确率"},
                List.of(new String[]{"政治", "85.5%"}, new String[]{"=危险公式", "100%"}));
        Path file = Paths.get(path);
        assertTrue(Files.exists(file));

        String content = Files.readString(file);
        assertTrue(content.startsWith("\uFEFF"), "应以 BOM 开头，保证 Excel 识别 UTF-8");
        assertTrue(content.contains("科目,正确率"));
        assertTrue(content.contains("政治,85.5%"));
        assertTrue(content.contains("'=危险公式"), "公式型单元格必须被中和");

        // 导出文件必须落在 exports 目录内
        assertTrue(file.toAbsolutePath().normalize().startsWith(
                Paths.get("exports").toAbsolutePath().normalize()), path);

        Files.deleteIfExists(file);
    }

    @Test
    void exportTextShouldWriteContent() throws IOException {
        String path = FileExportUtil.exportText("单元测试文本", "MindFlow 报告内容");
        Path file = Paths.get(path);
        assertEquals("MindFlow 报告内容", Files.readString(file));
        Files.deleteIfExists(file);
    }
}
