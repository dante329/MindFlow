package util;

import exception.BusinessException;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import javax.swing.JDialog;
import javax.swing.JPasswordField;
import javax.swing.SwingUtilities;
import java.awt.Component;
import java.awt.Container;
import java.awt.GraphicsEnvironment;
import java.awt.Window;
import java.awt.event.WindowEvent;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeFalse;

/**
 * 密码弹框行为测试（无图形界面时自动跳过）。
 *
 * <p><b>标记为 {@code @Tag("ui")}，默认测试套件会排除它</b>：本用例会真的弹出 6 个置顶模态窗口
 * 并抢焦点，跑一次普通测试就被打断 6 次，非常干扰。需要验证弹框行为时显式执行
 * {@code ./build.sh test-ui}（或 build.ps1 test-ui）。
 *
 * <p>直接调用 {@link PasswordDialog#read(String)} 而不是 ConsoleUtil.readPassword：
 * 本项目的 readPassword 会按环境分流——有系统控制台时走终端星号掩码，
 * 只有无控制台（IDEA 运行窗口）时才弹框。若从真实终端执行测试，
 * 走 ConsoleUtil 会进入 stty 分支并等待 /dev/tty 输入而挂住。
 */
@Tag("ui")
class PasswordDialogTest {
    @Test
    void everyPasswordPromptShouldOpenAndFocusMaskedInputAutomatically() throws Exception {
        assumeFalse(GraphicsEnvironment.isHeadless());
        String[] prompts = {
                "密码", "再输一次密码", "原密码", "新密码（至少 6 位）",
                "再输一次新密码", "输入当前密码确认删除（直接回车取消）"
        };
        for (String prompt : prompts) {
            CompletableFuture<String> result = CompletableFuture.supplyAsync(() -> PasswordDialog.read(prompt));
            JDialog dialog = awaitDialog(prompt);
            try {
                // quiet 模式不 toFront/requestFocus，窗口拿不到焦点属预期，跳过该断言
                if (!Boolean.getBoolean("mindflow.ui.quiet")) {
                    awaitPasswordFocus(dialog);
                }
                SwingUtilities.invokeAndWait(() -> {
                    JPasswordField input = passwordField(dialog);
                    // quiet 模式（自动化跑）下故意不置顶，避免抢焦点；
                    // 只有正常交互模式才断言置顶。
                    if (!Boolean.getBoolean("mindflow.ui.quiet")) {
                        assertTrue(dialog.isAlwaysOnTop());
                    }
                    assertTrue(dialog.isModal());
                    assertEquals('*', input.getEchoChar());
                    input.setText("fixture123");
                    input.postActionEvent();
                });
                assertEquals("fixture123", result.get(5, TimeUnit.SECONDS));
                assertFalse(dialog.isDisplayable());
            } finally {
                SwingUtilities.invokeAndWait(dialog::dispose);
            }
        }
    }

    @Test
    void closingDialogShouldCancelInputWithoutEndingTheProcess() throws Exception {
        assumeFalse(GraphicsEnvironment.isHeadless());
        CompletableFuture<String> result = CompletableFuture.supplyAsync(() -> PasswordDialog.read("取消测试"));
        JDialog dialog = awaitDialog("取消测试");
        try {
            SwingUtilities.invokeAndWait(() -> dialog.dispatchEvent(new WindowEvent(dialog, WindowEvent.WINDOW_CLOSING)));
            ExecutionException failure = assertThrows(ExecutionException.class, () -> result.get(5, TimeUnit.SECONDS));
            assertInstanceOf(BusinessException.class, failure.getCause());
            assertEquals("已取消密码输入。", failure.getCause().getMessage());
            assertFalse(dialog.isDisplayable());
        } finally {
            SwingUtilities.invokeAndWait(dialog::dispose);
        }
    }

    private static JDialog awaitDialog(String prompt) throws Exception {
        AtomicReference<JDialog> found = new AtomicReference<>();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        while (found.get() == null && System.nanoTime() < deadline) {
            SwingUtilities.invokeAndWait(() -> {
                for (Window window : Window.getWindows()) {
                    if (window instanceof JDialog dialog && dialog.isShowing()
                            && dialog.getTitle().equals("MindFlow - " + prompt)) {
                        found.set(dialog);
                    }
                }
            });
            if (found.get() == null) {
                Thread.sleep(20);
            }
        }
        assertNotNull(found.get(), "密码窗口应自动出现：" + prompt);
        return found.get();
    }

    private static void awaitPasswordFocus(JDialog dialog) throws Exception {
        AtomicReference<Boolean> focused = new AtomicReference<>(false);
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (!focused.get() && System.nanoTime() < deadline) {
            SwingUtilities.invokeAndWait(() -> focused.set(passwordField(dialog).isFocusOwner()));
            if (!focused.get()) {
                Thread.sleep(20);
            }
        }
        assertTrue(focused.get(), "密码框应自动获得输入焦点，无需点击");
    }

    private static JPasswordField passwordField(Container container) {
        for (Component component : container.getComponents()) {
            if (component instanceof JPasswordField field) {
                return field;
            }
            if (component instanceof Container child) {
                JPasswordField found = passwordField(child);
                if (found != null) {
                    return found;
                }
            }
        }
        return null;
    }
}
