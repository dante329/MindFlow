package util;

import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 登录失败限流器（防暴力破解 / 防撞库）
 *
 * <p>策略：
 * <ul>
 *   <li>同一账号连续失败达到 {@link #MAX_ATTEMPTS} 次后锁定，
 *       锁定时长按指数退避增长：{@code BASE_LOCK_SECONDS * 2^(锁定轮次-1)}，
 *       上限 {@link #MAX_LOCK_SECONDS} 秒。</li>
 *   <li>失败计数窗口为 {@link #WINDOW}，窗口内失败次数过期后自动重置，
 *       避免用户长期输错一次就被永久惩罚。</li>
 *   <li>登录成功后清除该账号的所有计数。</li>
 * </ul>
 *
 * <p>线程安全：内部使用 {@link ConcurrentHashMap}，可被后台提醒线程与主线程共享。
 */
public class LoginAttemptGuard {

    /** 触发锁定所需的连续失败次数 */
    public static final int MAX_ATTEMPTS = 5;
    /** 首次锁定时长（秒） */
    public static final long BASE_LOCK_SECONDS = 30;
    /** 最长锁定时长（秒） */
    public static final long MAX_LOCK_SECONDS = 900;
    /** 失败计数窗口 */
    public static final Duration WINDOW = Duration.ofMinutes(10);

    private static final LoginAttemptGuard INSTANCE = new LoginAttemptGuard();

    private final Map<String, State> states = new ConcurrentHashMap<>();

    public static LoginAttemptGuard getInstance() {
        return INSTANCE;
    }

    /** 测试隔离用：清空所有计数 */
    public void reset() {
        states.clear();
    }

    /**
     * 登录前检查账号是否处于锁定状态
     *
     * @param username 账号（大小写不敏感）
     * @return 剩余锁定秒数；0 表示未锁定
     */
    public long lockedSecondsRemaining(String username) {
        State state = states.get(normalize(username));
        if (state == null) {
            return 0;
        }
        synchronized (state) {
            if (state.lockedUntil == null) {
                return 0;
            }
            long remaining = Duration.between(Instant.now(), state.lockedUntil).getSeconds();
            if (remaining <= 0) {
                state.lockedUntil = null;
                return 0;
            }
            return remaining;
        }
    }

    public boolean isLocked(String username) {
        return lockedSecondsRemaining(username) > 0;
    }

    /**
     * 记录一次登录失败，必要时触发锁定
     *
     * @return 本次失败后账号被锁定的秒数；0 表示尚未锁定
     */
    public long recordFailure(String username) {
        String key = normalize(username);
        State state = states.computeIfAbsent(key, k -> new State());
        synchronized (state) {
            Instant now = Instant.now();
            // 计数窗口过期则重置
            if (state.firstFailureAt != null
                    && Duration.between(state.firstFailureAt, now).compareTo(WINDOW) > 0) {
                state.failures = 0;
                state.firstFailureAt = null;
                state.lockRounds = 0;
            }
            if (state.firstFailureAt == null) {
                state.firstFailureAt = now;
            }
            state.failures++;

            if (state.failures >= MAX_ATTEMPTS) {
                state.lockRounds++;
                long seconds = Math.min(
                        BASE_LOCK_SECONDS * (1L << Math.min(state.lockRounds - 1, 5)),
                        MAX_LOCK_SECONDS);
                state.lockedUntil = now.plusSeconds(seconds);
                state.failures = 0;
                state.firstFailureAt = null;
                return seconds;
            }
            return 0;
        }
    }

    /** 登录成功后清除计数 */
    public void recordSuccess(String username) {
        states.remove(normalize(username));
    }

    /** 当前剩余尝试次数（用于友好提示） */
    public int remainingAttempts(String username) {
        State state = states.get(normalize(username));
        if (state == null) {
            return MAX_ATTEMPTS;
        }
        synchronized (state) {
            if (state.firstFailureAt != null
                    && Duration.between(state.firstFailureAt, Instant.now()).compareTo(WINDOW) > 0) {
                return MAX_ATTEMPTS;
            }
            return Math.max(0, MAX_ATTEMPTS - state.failures);
        }
    }

    private static String normalize(String username) {
        return username == null ? "" : username.trim().toLowerCase();
    }

    /** 单账号的失败状态 */
    private static final class State {
        int failures;
        int lockRounds;
        Instant firstFailureAt;
        Instant lockedUntil;
    }
}
