package util;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 登录失败限流器单元测试（防暴力破解）
 */
class LoginAttemptGuardTest {

    private LoginAttemptGuard guard;

    @BeforeEach
    void setUp() {
        guard = LoginAttemptGuard.getInstance();
        guard.reset();
    }

    @Test
    void freshAccountShouldNotBeLocked() {
        assertEquals(0, guard.lockedSecondsRemaining("alice"));
        assertFalse(guard.isLocked("alice"));
        assertEquals(LoginAttemptGuard.MAX_ATTEMPTS, guard.remainingAttempts("alice"));
    }

    @Test
    void lockShouldTriggerAfterMaxAttempts() {
        long locked = 0;
        for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
            locked = guard.recordFailure("bob");
        }
        assertTrue(locked > 0, "达到最大失败次数后应返回锁定秒数");
        assertTrue(guard.isLocked("bob"));
        // 剩余秒数会随时间流逝递减，允许 1 秒误差
        long remaining = guard.lockedSecondsRemaining("bob");
        assertTrue(remaining >= locked - 1 && remaining <= locked,
                "剩余锁定秒数应接近 " + locked + "，实际 " + remaining);
    }

    @Test
    void lockDurationShouldGrowExponentially() {
        // 第一轮锁定
        for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
            guard.recordFailure("carol");
        }
        long first = guard.lockedSecondsRemaining("carol");

        // 第二轮：锁定期满后再次连续失败，时长应翻倍（指数退避）
        for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
            guard.recordFailure("carol");
        }
        long second = guard.lockedSecondsRemaining("carol");

        // 允许 1 秒的计时误差
        assertTrue(first >= LoginAttemptGuard.BASE_LOCK_SECONDS - 1
                        && first <= LoginAttemptGuard.BASE_LOCK_SECONDS,
                "首轮锁定应约为 " + LoginAttemptGuard.BASE_LOCK_SECONDS + " 秒，实际 " + first);
        assertTrue(second > first, "第二轮锁定应长于第一轮: " + second + " > " + first);
        assertTrue(second <= LoginAttemptGuard.BASE_LOCK_SECONDS * 2,
                "第二轮应为首轮两倍，实际 " + second);
        assertTrue(second <= LoginAttemptGuard.MAX_LOCK_SECONDS);
    }

    @Test
    void lockDurationShouldBeCapped() {
        // 连续触发多轮锁定，时长不应超过上限
        for (int round = 0; round < 8; round++) {
            for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
                guard.recordFailure("ivan");
            }
        }
        assertTrue(guard.lockedSecondsRemaining("ivan") <= LoginAttemptGuard.MAX_LOCK_SECONDS);
    }

    @Test
    void successShouldClearFailureCounters() {
        guard.recordFailure("dave");
        guard.recordFailure("dave");
        assertEquals(LoginAttemptGuard.MAX_ATTEMPTS - 2, guard.remainingAttempts("dave"));

        guard.recordSuccess("dave");
        assertEquals(LoginAttemptGuard.MAX_ATTEMPTS, guard.remainingAttempts("dave"));
        assertFalse(guard.isLocked("dave"));
    }

    @Test
    void usernameShouldBeCaseInsensitive() {
        for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
            guard.recordFailure("Erin");
        }
        assertTrue(guard.isLocked("erin"));
        assertTrue(guard.isLocked("  ERIN  "));
    }

    @Test
    void differentAccountsShouldBeTrackedSeparately() {
        for (int i = 0; i < LoginAttemptGuard.MAX_ATTEMPTS; i++) {
            guard.recordFailure("frank");
        }
        assertTrue(guard.isLocked("frank"));
        assertFalse(guard.isLocked("grace"));
    }

    @Test
    void nullUsernameShouldNotCrash() {
        assertDoesNotThrow(() -> guard.recordFailure(null));
        assertEquals(0, guard.lockedSecondsRemaining(null));
    }

    @Test
    void remainingAttemptsShouldDecreaseBeforeLock() {
        guard.recordFailure("heidi");
        assertEquals(LoginAttemptGuard.MAX_ATTEMPTS - 1, guard.remainingAttempts("heidi"));
        assertFalse(guard.isLocked("heidi"));
    }
}
