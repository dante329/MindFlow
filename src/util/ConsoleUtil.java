package util;

import exception.BusinessException;
import exception.EndOfInputException;

import java.util.List;
import java.util.Scanner;

/**
 * 控制台交互工具类
 * 提供统一的输入输出、菜单显示、格式化等功能
 */
public class ConsoleUtil {

    private static final Scanner SCANNER = new Scanner(System.in);

    /**
     * 控制台输出锁。
     * 后台复习提醒线程与主线程都会向 System.out 写内容，
     * 需要输出完整段落时在此锁内一次性打印，避免逐行交错。
     */
    public static final Object OUTPUT_LOCK = new Object();

    /**
     * 标准输入是否已耗尽（EOF）。
     * 管道输入 / Ctrl+D / 自动化脚本喂完指令后置位，主循环据此优雅退出，
     * 避免「读不到输入 → 空串 → 重新提示」的无限空转（会刷满 CPU 与终端）。
     */
    private static final java.util.concurrent.atomic.AtomicBoolean INPUT_EXHAUSTED =
            new java.util.concurrent.atomic.AtomicBoolean(false);

    /** 输入流是否已结束 */
    public static boolean isInputExhausted() {
        return INPUT_EXHAUSTED.get();
    }

    /** 测试或重启会话时重置 EOF 标记 */
    public static void resetInputState() {
        INPUT_EXHAUSTED.set(false);
    }

    // ANSI 颜色代码（部分终端支持）
    public static final String RESET = "\033[0m";
    public static final String RED = "\033[31m";
    public static final String GREEN = "\033[32m";
    public static final String YELLOW = "\033[33m";
    public static final String BLUE = "\033[34m";
    public static final String CYAN = "\033[36m";
    public static final String BOLD = "\033[1m";

    private ConsoleUtil() {
        // 工具类不允许实例化
    }

    /**
     * 获取全局 Scanner 实例
     */
    public static Scanner getScanner() {
        return SCANNER;
    }

    // ==================== 输出方法 ====================

    public static void printLine(String text) {
        System.out.println(text);
    }

    public static void printSuccess(String text) {
        System.out.println(GREEN + "✓ " + text + RESET);
    }

    public static void printError(String text) {
        System.out.println(RED + "✗ " + text + RESET);
    }

    public static void printWarning(String text) {
        System.out.println(YELLOW + "⚠ " + text + RESET);
    }

    public static void printInfo(String text) {
        System.out.println(CYAN + "ℹ " + text + RESET);
    }

    public static void printHeader(String title) {
        int width = 50;
        String padding = "═".repeat((width - title.length()) / 2);
        System.out.println();
        System.out.println(BOLD + CYAN + "╔" + "═".repeat(width) + "╗" + RESET);
        System.out.println(BOLD + CYAN + "║" + centerText(title, width) + "║" + RESET);
        System.out.println(BOLD + CYAN + "╚" + "═".repeat(width) + "╝" + RESET);
        System.out.println();
    }

    public static void printSeparator() {
        System.out.println("─".repeat(50));
    }

    public static void printMenu(String[] options) {
        System.out.println();
        for (int i = 0; i < options.length; i++) {
            System.out.println(BOLD + "  [" + (i + 1) + "]" + RESET + " " + options[i]);
        }
        System.out.println();
    }

    // ==================== 输入方法 ====================

    /**
     * 读取一行字符串输入。
     * 输入流耗尽（EOF）时返回空串并置位 {@link #isInputExhausted()}，
     * 由主循环判断后优雅退出，避免死循环刷屏。
     */
    public static String readLine(String prompt) {
        System.out.print(prompt + ": ");
        try {
            return SCANNER.nextLine().trim();
        } catch (java.util.NoSuchElementException | IllegalStateException e) {
            INPUT_EXHAUSTED.set(true);
            return "";
        }
    }

    /**
     * 读取整数输入，带重试
     */
    public static int readInt(String prompt) {
        while (true) {
            if (INPUT_EXHAUSTED.get()) {
                throw new EndOfInputException();
            }
            System.out.print(prompt + ": ");
            String input;
            try {
                input = SCANNER.nextLine().trim();
            } catch (java.util.NoSuchElementException | IllegalStateException e) {
                INPUT_EXHAUSTED.set(true);
                throw new EndOfInputException();
            }
            if (input.isEmpty()) {
                throw new BusinessException("输入为空");
            }
            try {
                return Integer.parseInt(input);
            } catch (NumberFormatException e) {
                printError("请输入有效的数字");
            }
        }
    }

    /**
     * 读取整数输入，限制范围
     */
    public static int readInt(String prompt, int min, int max) {
        while (true) {
            int value = readInt(prompt + " (" + min + "-" + max + ")");
            if (value >= min && value <= max) {
                return value;
            }
            printError("请输入 " + min + " 到 " + max + " 之间的数字");
        }
    }

    /**
     * 读取密码。
     *
     * <p>优先使用 {@link System#console()} 的 {@code readPassword()} 实现<b>无回显输入</b>，
     * 避免密码明文出现在终端上（旧实现直接复用 readLine，密码会被完整回显，
     * 旁人可见、也会被终端滚动缓冲/录屏留存）。
     *
     * <p>在 IDE 内嵌控制台或管道输入等场景 {@code System.console()} 为 null，
     * 此时降级为普通行读取，保证程序在开发/测试环境下依然可用。
     */
    public static String readPassword(String prompt) {
        java.io.Console console = System.console();
        if (console != null) {
            char[] chars = console.readPassword("%s: ", prompt);
            if (chars == null) {
                return "";
            }
            String value = new String(chars).trim();
            java.util.Arrays.fill(chars, '\0'); // 尽快清零，减少明文在内存中的存活时间
            return value;
        }
        // 降级路径：无 Console（IDE / 管道）
        if (INPUT_EXHAUSTED.get()) {
            throw new EndOfInputException();
        }
        System.out.print(prompt + "（当前环境不支持隐藏输入）: ");
        try {
            return SCANNER.nextLine().trim();
        } catch (java.util.NoSuchElementException | IllegalStateException e) {
            INPUT_EXHAUSTED.set(true);
            return "";
        }
    }

    /**
     * 确认操作 (y/n)
     */
    public static boolean confirm(String prompt) {
        String answer = readLine(prompt + " (y/n)");
        return "y".equalsIgnoreCase(answer) || "yes".equalsIgnoreCase(answer);
    }

    /**
     * 读取考试年份并推算初试日期。
     * 用户直接输入四位考试年份（如 2027），初试为该年12月最后一个周六。
     *
     * @param prompt 提示文字
     * @return yyyy-MM-dd 格式的初试日期字符串
     */
    public static String readExamDate(String prompt) {
        while (true) {
            String input = readLine(prompt + " (如: 2027)");
            String digits = input.replaceAll("[^0-9]", "");
            if (digits.isEmpty()) {
                printError("请输入四位考试年份，如 2027");
                continue;
            }
            int examYear = Integer.parseInt(digits);
            if (examYear < 2000 || examYear > 2099) {
                printError("请输入合理的四位年份，如 2027");
                continue;
            }
            String date = calcLastSaturdayOfDecember(examYear);
            printInfo(examYear + "年初试日期: " + date);
            return date;
        }
    }

    /**
     * 计算某年12月最后一个周六的日期（考研初试日）。
     */
    private static String calcLastSaturdayOfDecember(int year) {
        // 12月31日是周几
        java.time.LocalDate dec31 = java.time.LocalDate.of(year, 12, 31);
        int dow = dec31.getDayOfWeek().getValue(); // 1=Mon ... 7=Sun
        // 周六=6，往前推 (dow - 6 + 7) % 7 天
        int daysBack = (dow - 6 + 7) % 7;
        java.time.LocalDate lastSat = dec31.minusDays(daysBack);
        return lastSat.toString(); // yyyy-MM-dd
    }

    /**
     * 从菜单中选择一项，返回 1-based 索引（不含返回选项）。
     */
    public static int selectFromMenu(String[] options) {
        printMenu(options);
        return readInt("请选择", 1, options.length);
    }

    /**
     * 从菜单中选择一项，自动追加 [0] 返回上一级，选择该项时返回 0。
     */
    public static int selectFromMenuWithBack(String[] options) {
        printMenu(options);
        System.out.println(BOLD + "  [0]" + RESET + " 返回上一级");
        System.out.println();
        return readInt("请选择", 0, options.length);
    }

    // ==================== 表格输出 ====================

    /**
     * 简易表格打印
     *
     * @param headers 表头
     * @param rows    数据行
     */
    public static void printTable(String[] headers, List<String[]> rows) {
        // 计算每列最大宽度
        int[] widths = new int[headers.length];
        for (int i = 0; i < headers.length; i++) {
            widths[i] = headers[i].length();
        }
        for (String[] row : rows) {
            for (int i = 0; i < Math.min(row.length, widths.length); i++) {
                widths[i] = Math.max(widths[i], row[i] != null ? row[i].length() : 0);
            }
        }

        // 打印表头
        StringBuilder headerLine = new StringBuilder("│ ");
        StringBuilder separator = new StringBuilder("├");
        for (int i = 0; i < headers.length; i++) {
            headerLine.append(padRight(headers[i], widths[i])).append(" │ ");
            separator.append("─".repeat(widths[i] + 2)).append("┼");
        }
        separator.deleteCharAt(separator.length() - 1);
        separator.append("┤");

        System.out.println(separator);
        System.out.println(BOLD + headerLine + RESET);
        System.out.println(separator);

        // 打印数据行
        for (String[] row : rows) {
            StringBuilder rowLine = new StringBuilder("│ ");
            for (int i = 0; i < headers.length; i++) {
                String cell = (i < row.length && row[i] != null) ? row[i] : "";
                rowLine.append(padRight(cell, widths[i])).append(" │ ");
            }
            System.out.println(rowLine);
        }
        System.out.println(separator);
    }

    // ==================== 辅助方法 ====================

    private static String padRight(String text, int length) {
        if (text.length() >= length) {
            return text;
        }
        return text + " ".repeat(length - text.length());
    }

    private static String centerText(String text, int width) {
        int totalPadding = width - text.length();
        int leftPad = totalPadding / 2;
        int rightPad = totalPadding - leftPad;
        return " ".repeat(Math.max(0, leftPad)) + text + " ".repeat(Math.max(0, rightPad));
    }

    /**
     * 清屏（简单方式：输出多个空行）
     */
    public static void clearScreen() {
        System.out.println("\n".repeat(3));
    }

    /**
     * 暂停等待用户按键
     */
    public static void pause() {
        if (INPUT_EXHAUSTED.get()) {
            return;
        }
        System.out.print("\n按回车键继续...");
        try {
            SCANNER.nextLine();
        } catch (java.util.NoSuchElementException | IllegalStateException e) {
            INPUT_EXHAUSTED.set(true);
        }
    }
}
