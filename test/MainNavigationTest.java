import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import service.UserService;
import util.DbUtil;

import java.io.BufferedWriter;
import java.io.File;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 主菜单导航回归测试：用真实子进程驱动 CLI，验证本版本的返回/退出语义。
 *
 * <p>本项目与「所有 0 都只返回主菜单、进程只能靠 Ctrl+C 结束」的做法不同：
 * <ul>
 *   <li>认证菜单与主菜单的 {@code [0]} 是<b>退出程序</b>，走 main() 的 finally 幂等 shutdown()；</li>
 *   <li>子菜单的 {@code [0]} 是<b>返回上一级</b>，进程继续运行；</li>
 *   <li>空输入在没有默认值的菜单里会提示「请输入数字。」并重新等待，不崩溃、不退出；</li>
 *   <li>账号统一用用户名展示，不再维护独立昵称（与组员 V2.0 口径一致）。</li>
 * </ul>
 *
 * <p>素材来源：吸收组员 V2.0 包中的 MainNavigationTest 子进程驱动骨架，
 * 断言按本版本真实语义重写（原版断言无「0. 退出」、无昵称，与本项目不符）。
 */
class MainNavigationTest {
    @TempDir
    Path tempDir;

    @Test
    void zeroAtAccountMenuShouldExitCleanly() throws Exception {
        try (AppProcess app = new AppProcess(false)) {
            app.awaitPrompts(1);
            assertTrue(app.output().contains("0. 退出"), app.output());
            app.send("0\n");
            app.finish();                       // 断言退出码 0
            assertEquals(1, occurrences(app.output(), "MindFlow 考研复习"), app.output());
        }
    }

    @Test
    void zeroAtMainMenuShouldExitCleanly() throws Exception {
        try (AppProcess app = new AppProcess(true)) {
            app.awaitPrompts(1);
            assertTrue(app.output().contains("0. 退出"), app.output());
            app.send("0\n");
            app.finish();
            assertEquals(1, occurrences(app.output(), "今天已做"), app.output());
        }
    }

    @Test
    void blankInputShouldRepromptWithoutExiting() throws Exception {
        try (AppProcess app = new AppProcess(true)) {
            app.awaitPrompts(1);
            app.send("\n");                     // 主菜单无默认值，空输入应提示后继续等待
            app.awaitPrompts(2);
            assertTrue(app.process.isAlive(), app.output());
            assertTrue(app.output().contains("请输入数字。"), app.output());
            app.send("0\n");
            app.finish();
        }
    }

    @Test
    void nestedMenuZeroShouldReturnOneLevelAndKeepRunning() throws Exception {
        try (AppProcess app = new AppProcess(true)) {
            app.awaitPrompts(1);
            app.send("5\n");                    // 更多
            app.awaitPrompts(2);
            assertTrue(app.output().contains("0. 返回"), app.output());
            app.send("0\n");                    // 返回主菜单，进程不应结束
            app.awaitPrompts(3);
            assertTrue(app.process.isAlive(), app.output());
            assertEquals(2, occurrences(app.output(), "今天已做"), app.output());
            app.send("0\n");                    // 这次才是退出
            app.finish();
        }
    }

    @Test
    void profileEditingShouldUpdateGoalsWithoutNickname() throws Exception {
        try (AppProcess app = new AppProcess(true)) {
            app.awaitPrompts(1);
            // 更多 → 账号管理 → 修改个人信息：院校/专业/考试年份/考试日期（不再问昵称）
            app.send("5\n3\n1\n目标大学\n计算机技术\n2028\n2027-12-25\n");
            app.awaitPrompts(4);
            assertTrue(app.output().contains("个人信息已更新"), app.output());
            assertFalse(app.output().contains("昵称"), app.output());
            assertTrue(app.process.isAlive(), app.output());
            app.send("0\n");
            app.finish();
            // 账号统一用用户名展示，旧库里不同的 nickname 不再影响界面
            assertTrue(app.output().contains("menu_user，今天已做"), app.output());
            assertFalse(app.output().contains("menu_display_name"), app.output());
        }
    }

    @Test
    void closedInputStreamShouldExitGracefully() throws Exception {
        try (AppProcess app = new AppProcess(true)) {
            app.awaitPrompts(1);
            app.input.close();                  // 模拟管道输入耗尽 / Ctrl+D
            assertTrue(app.process.waitFor(10, TimeUnit.SECONDS), app.output());
            assertEquals(0, app.process.exitValue(), app.output());
        }
    }

    private static int occurrences(String text, String token) {
        return (text.length() - text.replace(token, "").length()) / token.length();
    }

    private final class AppProcess implements AutoCloseable {
        private final Process process;
        private final BufferedWriter input;
        private final StringBuilder captured = new StringBuilder();
        private final Thread reader;

        AppProcess(boolean signedIn) throws Exception {
            String classPath = String.join(File.pathSeparator,
                    location(Main.class), location(MainNavigationTest.class),
                    location(Test.class), location(org.sqlite.JDBC.class),
                    location(org.slf4j.Logger.class), location(org.slf4j.nop.NOPServiceProvider.class));
            process = new ProcessBuilder(
                    Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                    "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8",
                    "-Djava.awt.headless=true",
                    "-Dmindflow.pbkdf2.iterations=1000", "-Dmindflow.log.level=ERROR",
                    "-Dmindflow.db.path=" + tempDir.resolve("menu.db"),
                    "-cp", classPath, Fixture.class.getName(), Boolean.toString(signedIn))
                    .redirectErrorStream(true).start();
            input = new BufferedWriter(new OutputStreamWriter(process.getOutputStream(), StandardCharsets.UTF_8));
            reader = new Thread(() -> {
                try (var output = new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8)) {
                    char[] buffer = new char[1024];
                    int length;
                    while ((length = output.read(buffer)) != -1) {
                        synchronized (captured) {
                            captured.append(buffer, 0, length);
                        }
                    }
                } catch (java.io.IOException ignored) {
                    // 失败清理时子进程的管道会关闭。
                }
            }, "mindflow-test-output");
            reader.setDaemon(true);
            reader.start();
        }

        void send(String text) throws Exception {
            input.write(text);
            input.flush();
        }

        String output() {
            synchronized (captured) {
                return captured.toString();
            }
        }

        void awaitPrompts(int count) throws Exception {
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
            while (occurrences(output(), "请选择") < count && process.isAlive() && System.nanoTime() < deadline) {
                Thread.sleep(10);
            }
            assertEquals(count, occurrences(output(), "请选择"), output());
        }

        void finish() throws Exception {
            input.close();
            assertTrue(process.waitFor(10, TimeUnit.SECONDS), output());
            reader.join(1000);
            assertEquals(0, process.exitValue(), output());
        }

        @Override
        public void close() throws Exception {
            if (process.isAlive()) {
                process.destroyForcibly();
                process.waitFor(5, TimeUnit.SECONDS);
            }
            reader.join(1000);
        }
    }

    private static String location(Class<?> type) throws Exception {
        return Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toString();
    }

    /** 子进程入口：先备好账号与一道错题，再进入真实 Main 菜单循环。 */
    public static class Fixture {
        public static void main(String[] args) {
            if (Boolean.parseBoolean(args[0])) {
                DbUtil database = DbUtil.getInstance();
                database.initDatabase();
                UserService users = UserService.getInstance();
                var user = users.register("menu_user", "test1234");
                var subject = dao.SubjectDao.getInstance().findByUserId(user.getUserId()).get(0);
                int questionId = dao.QuestionDao.getInstance().insert(new model.ChoiceQuestion(
                        subject.getSubjectId(), 1, "测试题目", "甲", "乙", "丙", "丁", "A"));
                dao.WrongQuestionDao.getInstance().addOrUpdate(user.getUserId(), questionId);
                // 让旧库里的 nickname 与用户名不同，验证界面一律用用户名、不受旧昵称影响
                database.runInTransaction(connection -> {
                    try (var statement = connection.createStatement()) {
                        statement.executeUpdate("UPDATE users SET nickname = 'menu_display_name'");
                    }
                });
                users.login("menu_user", "test1234");
            }
            Main.main(new String[0]);
        }
    }
}
