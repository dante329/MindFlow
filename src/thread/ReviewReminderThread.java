package thread;

import dao.ReviewReminderDao;
import model.ReviewReminder;
import service.ReviewService;
import util.ConsoleUtil;
import util.LogUtil;

import java.time.LocalDate;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

/**
 * 复习提醒线程（多线程）
 *
 * <p>使用 {@link ScheduledExecutorService} 定期检查到期的艾宾浩斯复习任务，
 * 体现 Thread / Runnable / 线程池 / 守护线程的使用。
 *
 * <p>本轮加固：
 * <ul>
 *   <li><b>并发安全</b>：数据库访问统一经由 DbUtil 的全局可重入锁，
 *       后台线程与主线程不会交错写入 SQLite（旧实现依赖「每次新建连接」侥幸避开竞争，
 *       现在共享连接后必须显式串行化）；</li>
 *   <li><b>输出不打架</b>：提醒文本先在内存中拼好，再在 ConsoleUtil 的输出锁内一次性打印，
 *       避免与用户正在进行的答题交互逐行交错；</li>
 *   <li><b>不重复轰炸</b>：同一天内相同数量/内容的到期提醒只播报一次（旧实现每 5 分钟重复刷屏）；</li>
 *   <li><b>状态可见性</b>：running 使用 {@link AtomicBoolean}，配合 volatile 引用保证跨线程可见；</li>
 *   <li><b>异常不杀线程</b>：scheduleAtFixedRate 的任务若抛出异常会被静默取消后续调度，
 *       因此整个 check 体被 try/catch 包裹并记录日志；</li>
 *   <li><b>顺带维护</b>：每天清理一次历史已复习记录，防止 review_reminders 无限膨胀。</li>
 * </ul>
 */
public class ReviewReminderThread implements Runnable {

    /** 检查间隔（分钟） */
    private static final long CHECK_INTERVAL_MINUTES = 5;

    /** 历史已复习记录保留条数 */
    private static final int KEEP_REVIEWED = 500;

    private final int userId;
    private final ReviewReminderDao reminderDao = ReviewReminderDao.getInstance();
    private final ReviewService reviewService = ReviewService.getInstance();

    private final AtomicBoolean running = new AtomicBoolean(false);
    private final AtomicReference<ScheduledExecutorService> schedulerRef = new AtomicReference<>();

    /** 上一次播报的指纹（日期 + 到期数量），用于同一天内去重 */
    private final AtomicReference<String> lastNotifiedFingerprint = new AtomicReference<>("");
    /** 上一次执行维护清理的日期 */
    private final AtomicReference<LocalDate> lastMaintenanceDate = new AtomicReference<>(LocalDate.now());

    public ReviewReminderThread(int userId) {
        this.userId = userId;
    }

    @Override
    public void run() {
        checkAndNotify();
    }

    /**
     * 启动定时检查（每 5 分钟一次，守护线程）
     */
    public void startScheduled() {
        ScheduledExecutorService scheduler = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "ReviewReminder-Thread");
            t.setDaemon(true); // 守护线程：主程序退出时自动结束
            return t;
        });
        schedulerRef.set(scheduler);
        running.set(true);
        scheduler.scheduleAtFixedRate(this::safeCheck,
                0, CHECK_INTERVAL_MINUTES, TimeUnit.MINUTES);
        ConsoleUtil.printInfo("[复习提醒] 后台线程已启动，每 " + CHECK_INTERVAL_MINUTES + " 分钟检查一次");
    }

    /**
     * 停止定时检查
     */
    public void stop() {
        if (!running.compareAndSet(true, false)) {
            return; // 已经停止，避免重复打印
        }
        ScheduledExecutorService scheduler = schedulerRef.getAndSet(null);
        if (scheduler != null && !scheduler.isShutdown()) {
            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(3, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException e) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
        ConsoleUtil.printInfo("[复习提醒] 后台线程已停止");
    }

    /** 包裹异常，防止定时任务被静默取消 */
    private void safeCheck() {
        try {
            checkAndNotify();
            maintenanceIfNeeded();
        } catch (Exception e) {
            LogUtil.error("[复习提醒] 后台检查异常", e);
        }
    }

    /**
     * 检查并通知到期的复习任务
     */
    private void checkAndNotify() {
        if (!running.get()) {
            return;
        }
        List<ReviewReminder> dueReminders = reminderDao.findDueToday(userId);
        if (dueReminders.isEmpty()) {
            return;
        }

        String fingerprint = LocalDate.now() + "#" + dueReminders.size();
        // 同一天内相同规模的到期提醒只播报一次，避免每 5 分钟刷屏
        if (fingerprint.equals(lastNotifiedFingerprint.get())) {
            return;
        }
        lastNotifiedFingerprint.set(fingerprint);

        StringBuilder sb = new StringBuilder();
        sb.append(System.lineSeparator());
        sb.append(String.format("📚 复习提醒: 你有 %d 道题需要复习！（主菜单选择「检查复习提醒」立即开始）%n",
                dueReminders.size()));
        int shown = Math.min(dueReminders.size(), 5);
        for (int i = 0; i < shown; i++) {
            ReviewReminder r = dueReminders.get(i);
            sb.append(String.format("    - 题目ID:%d | 第%d轮复习 | 计划日期:%s%n",
                    r.getQuestionId(), r.getReviewStage(), r.getReviewDate()));
        }
        if (dueReminders.size() > shown) {
            sb.append(String.format("    - ... 其余 %d 条略%n", dueReminders.size() - shown));
        }

        // 一次性输出，减少与主线程交互内容的交错
        synchronized (ConsoleUtil.OUTPUT_LOCK) {
            System.out.print(sb);
        }
    }

    /** 每天清理一次历史已复习记录 */
    private void maintenanceIfNeeded() {
        LocalDate today = LocalDate.now();
        if (today.equals(lastMaintenanceDate.get())) {
            return;
        }
        lastMaintenanceDate.set(today);
        int purged = reviewService.purgeReviewed(userId, KEEP_REVIEWED);
        if (purged > 0) {
            LogUtil.info("[复习提醒] 已清理历史复习记录 {} 条", purged);
        }
    }

    /**
     * 手动触发一次检查（忽略当日去重，确保用户主动点击时一定有反馈）
     */
    public void manualCheck() {
        lastNotifiedFingerprint.set("");
        boolean wasRunning = running.get();
        if (!wasRunning) {
            running.set(true);
        }
        try {
            checkAndNotify();
        } finally {
            if (!wasRunning) {
                running.set(false);
            }
        }
    }

    public boolean isRunning() {
        return running.get();
    }

    public int getUserId() {
        return userId;
    }
}
