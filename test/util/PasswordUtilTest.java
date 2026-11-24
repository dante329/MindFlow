package util;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 密码工具类单元测试
 *
 * <p>覆盖 PBKDF2 新格式、SHA-256 旧格式兼容、透明升级判定与密码强度策略。
 * 测试通过系统属性把迭代次数降到 1000，避免拖慢测试套件
 * （生产默认 210000 次）。
 */
class PasswordUtilTest {

    @BeforeAll
    static void speedUpHashing() {
        System.setProperty("mindflow.pbkdf2.iterations", "1000");
    }

    // ==================== PBKDF2 基本行为 ====================

    @Test
    void hashPasswordShouldReturnVersionedPbkdf2Format() {
        String hashed = PasswordUtil.hashPassword("abc12345");
        assertNotNull(hashed);
        // 格式: pbkdf2-sha256$iterations$salt$hash
        String[] parts = hashed.split("\\$");
        assertEquals(4, parts.length);
        assertEquals(PasswordUtil.ALGORITHM_ID, parts[0]);
        assertEquals("1000", parts[1]);
        assertFalse(parts[2].isEmpty());
        assertFalse(parts[3].isEmpty());
    }

    @Test
    void verifyCorrectPasswordShouldReturnTrue() {
        String hashed = PasswordUtil.hashPassword("mypassword1");
        assertTrue(PasswordUtil.verifyPassword("mypassword1", hashed));
    }

    @Test
    void verifyWrongPasswordShouldReturnFalse() {
        String hashed = PasswordUtil.hashPassword("mypassword1");
        assertFalse(PasswordUtil.verifyPassword("wrongpassword1", hashed));
    }

    @Test
    void samePasswordHashedTwiceShouldBeDifferent() {
        // 因为盐值不同，两次哈希结果应该不一样
        String hash1 = PasswordUtil.hashPassword("samepass1");
        String hash2 = PasswordUtil.hashPassword("samepass1");
        assertNotEquals(hash1, hash2);
        // 但两者都应能校验通过
        assertTrue(PasswordUtil.verifyPassword("samepass1", hash1));
        assertTrue(PasswordUtil.verifyPassword("samepass1", hash2));
    }

    @Test
    void verifyWithNullStoredPasswordShouldReturnFalse() {
        assertFalse(PasswordUtil.verifyPassword("test1234", null));
    }

    @Test
    void verifyWithNullRawPasswordShouldReturnFalse() {
        assertFalse(PasswordUtil.verifyPassword(null, PasswordUtil.hashPassword("test1234")));
    }

    @Test
    void verifyWithInvalidFormatShouldReturnFalse() {
        assertFalse(PasswordUtil.verifyPassword("test1234", "no-colon-here"));
        assertFalse(PasswordUtil.verifyPassword("test1234", ""));
        assertFalse(PasswordUtil.verifyPassword("test1234", "   "));
        assertFalse(PasswordUtil.verifyPassword("test1234", "pbkdf2-sha256$abc$!!$??"));
    }

    @Test
    void verifyWithTamperedHashShouldReturnFalse() {
        String hashed = PasswordUtil.hashPassword("test1234");
        String tampered = hashed.substring(0, hashed.length() - 4) + "AAAA";
        assertFalse(PasswordUtil.verifyPassword("test1234", tampered));
    }

    // ==================== 旧格式兼容与透明升级 ====================

    @Test
    void legacySha256HashShouldStillVerify() {
        String legacy = legacyHash("legacyPass1");
        assertTrue(PasswordUtil.verifyPassword("legacyPass1", legacy));
        assertFalse(PasswordUtil.verifyPassword("wrongPass1", legacy));
    }

    @Test
    void legacyHashShouldBeFlaggedForRehash() {
        String legacy = legacyHash("legacyPass1");
        assertTrue(PasswordUtil.needsRehash(legacy), "旧 SHA-256 哈希必须被标记为需要升级");

        String modern = PasswordUtil.hashPassword("legacyPass1");
        assertFalse(PasswordUtil.needsRehash(modern), "当前迭代次数的 PBKDF2 无需升级");
    }

    @Test
    void lowIterationHashShouldBeFlaggedForRehash() {
        String weak = PasswordUtil.hashPassword("weakpass1", 10);
        assertTrue(PasswordUtil.needsRehash(weak));
        // 升级前仍必须能正常校验，不能把用户锁在门外
        assertTrue(PasswordUtil.verifyPassword("weakpass1", weak));
    }

    @Test
    void nullOrGarbageStoredHashNeedsRehash() {
        assertTrue(PasswordUtil.needsRehash(null));
        assertTrue(PasswordUtil.needsRehash("garbage"));
    }

    // ==================== 密码强度策略 ====================

    @Test
    void tooShortPasswordShouldBeRejected() {
        assertNotNull(PasswordUtil.checkPasswordPolicy("ab1"));
        assertNotNull(PasswordUtil.checkPasswordPolicy(null));
    }

    @Test
    void digitsOnlyPasswordShouldBeRejected() {
        assertNotNull(PasswordUtil.checkPasswordPolicy("12345678"));
    }

    @Test
    void lettersOnlyPasswordShouldBeRejected() {
        assertNotNull(PasswordUtil.checkPasswordPolicy("abcdefgh"));
    }

    @Test
    void validPasswordShouldPassPolicy() {
        assertNull(PasswordUtil.checkPasswordPolicy("kaoyan2027"));
    }

    @Test
    void overlongPasswordShouldBeRejected() {
        assertNotNull(PasswordUtil.checkPasswordPolicy("a1".repeat(200)));
    }

    // ==================== 辅助：复现旧版 SHA-256 格式 ====================

    private static String legacyHash(String rawPassword) {
        try {
            byte[] salt = new byte[16];
            SecureRandom random = SecureRandom.getInstance("SHA1PRNG");
            random.setSeed(20261123L);
            random.nextBytes(salt);

            String saltBase64 = Base64.getEncoder().encodeToString(salt);
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hashBytes = digest.digest((saltBase64 + rawPassword).getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte b : hashBytes) {
                sb.append(String.format("%02x", b));
            }
            return saltBase64 + ":" + sb;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
