package util;

import exception.BusinessException;
import exception.EndOfInputException;

import javax.swing.JDialog;
import javax.swing.JOptionPane;
import javax.swing.JPasswordField;
import javax.swing.SwingUtilities;
import javax.swing.WindowConstants;
import java.awt.GraphicsEnvironment;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.lang.reflect.InvocationTargetException;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;

/** IDEA 等没有系统控制台的环境使用独立密码框，避免输入被 IDE 明文回显。 */
final class PasswordDialog {
    private PasswordDialog() {
    }

    static String read(String prompt) {
        if (GraphicsEnvironment.isHeadless()) {
            throw new BusinessException("当前环境无法安全输入密码，请在系统终端或图形界面中运行。");
        }
        if (SwingUtilities.isEventDispatchThread()) {
            return showDialog(prompt);
        }

        AtomicReference<String> password = new AtomicReference<>();
        try {
            SwingUtilities.invokeAndWait(() -> password.set(showDialog(prompt)));
            return password.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new EndOfInputException();
        } catch (InvocationTargetException e) {
            if (e.getCause() instanceof BusinessException businessException) {
                throw businessException;
            }
            throw new BusinessException("无法打开密码输入窗口，请在系统终端中运行。");
        }
    }

    private static String showDialog(String prompt) {
        JPasswordField input = new JPasswordField(24);
        input.setEchoChar('*');
        String confirm = "确认";
        JOptionPane pane = new JOptionPane(new Object[]{prompt, input},
                JOptionPane.QUESTION_MESSAGE, JOptionPane.OK_CANCEL_OPTION,
                null, new Object[]{confirm, "取消"}, confirm);
        JDialog dialog = pane.createDialog("MindFlow - " + prompt);
        dialog.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        // 置顶 + 自动请求焦点 + 居中：从 IDEA 运行窗口切过来时密码框能直接抢到焦点，
        // 不需要用户先点一下窗口再点输入框。
        // 自动化测试可用 -Dmindflow.ui.quiet=true 关掉置顶抢焦点，避免打断正在做的事。
        boolean quiet = Boolean.getBoolean("mindflow.ui.quiet");
        dialog.setAlwaysOnTop(!quiet);
        dialog.setAutoRequestFocus(!quiet);
        dialog.setLocationRelativeTo(null);
        input.addActionListener(event -> pane.setValue(confirm));
        dialog.addWindowListener(new WindowAdapter() {
            @Override
            public void windowOpened(WindowEvent event) {
                if (!quiet) {
                    dialog.toFront();
                    dialog.requestFocus();
                }
                SwingUtilities.invokeLater(input::requestFocusInWindow);
            }

            @Override
            public void windowActivated(WindowEvent event) {
                // 窗口被重新激活（例如切走再切回）时把焦点还给密码框
                SwingUtilities.invokeLater(input::requestFocusInWindow);
            }
        });

        try {
            dialog.setVisible(true);
            if (!confirm.equals(pane.getValue())) {
                throw new BusinessException("已取消密码输入。");
            }
            char[] password = input.getPassword();
            try {
                return new String(password);
            } finally {
                Arrays.fill(password, '\0');
            }
        } finally {
            input.setText("");
            dialog.dispose();
        }
    }
}
