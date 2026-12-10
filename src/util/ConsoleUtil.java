package util;

import exception.EndOfInputException;

import java.io.BufferedReader;
import java.io.Console;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class ConsoleUtil {
    private static final Console CONSOLE = System.console();
    private static final BufferedReader INPUT = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));

    private ConsoleUtil() {
    }

    public static void printSuccess(String text) {
        System.out.println(text);
    }

    public static void printError(String text) {
        System.out.println(text);
    }

    public static void printWarning(String text) {
        System.out.println(text);
    }

    public static void printInfo(String text) {
        System.out.println(text);
    }

    public static void printHeader(String title) {
        System.out.println();
        System.out.println(title);
        System.out.println("------------------------");
    }

    public static String readLine(String prompt) {
        System.out.print(prompt + "：");
        System.out.flush();
        try {
            String input = CONSOLE == null ? INPUT.readLine() : CONSOLE.readLine();
            if (input == null) {
                throw new EndOfInputException();
            }
            return input.trim();
        } catch (IOException e) {
            throw new EndOfInputException();
        }
    }

    public static int readInt(String prompt) {
        return readInt(prompt, Integer.MIN_VALUE, Integer.MAX_VALUE, null);
    }

    public static int readInt(String prompt, int min, int max) {
        return readInt(prompt, min, max, null);
    }

    public static int readInt(String prompt, int min, int max, Integer defaultValue) {
        String suffix = defaultValue == null ? "" : "（回车选 " + defaultValue + "）";
        while (true) {
            String input = readLine(prompt + suffix);
            if (input.isEmpty() && defaultValue != null) {
                return defaultValue;
            }
            try {
                int value = Integer.parseInt(input);
                if (value >= min && value <= max) {
                    return value;
                }
                printError("请输入 " + min + " 到 " + max + " 之间的数字。");
            } catch (NumberFormatException e) {
                printError("请输入数字。");
            }
        }
    }

    public static String readPassword(String prompt) {
        if (CONSOLE == null) {
            // 无系统控制台（IDEA 运行窗口等）：有图形界面才弹密码框，
            // 纯无头环境由 PasswordDialog 给出明确提示，这里不要先承诺「会弹框」。
            if (!java.awt.GraphicsEnvironment.isHeadless()) {
                System.out.println(prompt + "：请在弹出的密码框中输入。");
            }
            return PasswordDialog.read(prompt).trim();
        }
        System.out.print(prompt + "：");
        System.out.flush();
        return MaskedPassword.read().trim();
    }

    public static boolean confirm(String prompt) {
        return "y".equalsIgnoreCase(readLine(prompt + "（y 确认，回车取消）"));
    }

    public static int selectFromMenu(String zeroOption, String... options) {
        return selectFromMenu(zeroOption, null, options);
    }

    private static int selectFromMenu(String zeroOption, Integer defaultChoice, String... options) {
        for (int i = 0; i < options.length; i++) {
            System.out.printf("  %d. %s%n", i + 1, options[i]);
        }
        System.out.println("  0. " + zeroOption);
        return readInt("请选择", 0, options.length, defaultChoice);
    }

    public static int selectFromMenuWithBack(String... options) {
        // 子菜单直接回车即返回上一级（与组员 V2.0 的便捷操作一致）。
        // 标签仍用「返回」而不是「返回主菜单」：本项目子菜单 0 只回上一级，
        // 顶层认证/主菜单的 0 是退出程序，写成「返回主菜单」会与实际行为不符。
        return selectFromMenuWithBack(0, options);
    }

    public static int selectFromMenuWithBack(int defaultChoice, String... options) {
        return selectFromMenu("返回", defaultChoice, options);
    }

    public static void pause() {
        readLine("按回车返回");
    }
}
