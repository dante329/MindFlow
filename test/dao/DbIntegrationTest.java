package dao;

import model.AnswerRecord;
import model.ChoiceQuestion;
import model.DailyPlan;
import model.Question;
import model.ReviewReminder;
import model.Subject;
import model.User;
import model.WrongQuestion;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import service.ReviewService;
import util.DbUtil;
import util.PasswordUtil;

import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 数据访问层集成测试（使用临时 SQLite 库，不污染 mindflow.db）
 *
 * <p>覆盖本轮修复的关键行为：
 * <ul>
 *   <li>共享连接 + 事务原子性（含嵌套 savepoint 回滚）</li>
 *   <li>错题本 UPSERT 的并发安全（TOCTOU 修复）</li>
 *   <li>艾宾浩斯复习阶段推进闭环（旧实现永远停在第 1 阶段）</li>
 *   <li>连续打卡天数的真实语义</li>
 *   <li>批量查询（消除 N+1）与 LIKE 通配符转义</li>
 *   <li>schema 版本迁移</li>
 * </ul>
 */
class DbIntegrationTest {

    @TempDir
    Path tempDir;

    private int userId;
    private int subjectId;
    private int questionId;

    @BeforeEach
    void setUp() {
        System.setProperty("mindflow.pbkdf2.iterations", "1000");
        Path dbFile = tempDir.resolve("test-" + System.nanoTime() + ".db");
        System.setProperty("mindflow.db.path", dbFile.toString());
        DbUtil.resetInstanceForTest();
        DbUtil.getInstance().initDatabase();

        // 准备基础数据：用户 → 科目 → 题目
        User user = new User("tester", PasswordUtil.hashPassword("test1234"), "测试员");
        userId = UserDao.getInstance().insert(user);

        Subject subject = new Subject(userId, "政治", "测试科目", 100);
        subjectId = SubjectDao.getInstance().insert(subject);

        ChoiceQuestion q = new ChoiceQuestion(subjectId, 3, "马克思主义哲学的直接理论来源是",
                "古希腊哲学", "德国古典哲学", "英国古典政治经济学", "法国空想社会主义", "B");
        questionId = QuestionDao.getInstance().insert(q);
    }

    @AfterEach
    void tearDown() {
        DbUtil.resetInstanceForTest();
        System.clearProperty("mindflow.db.path");
    }

    // ==================== schema 与迁移 ====================

    @Test
    void initDatabaseShouldReachTargetSchemaVersion() {
        Integer version = DbUtil.getInstance().executeInTransaction(conn -> {
            try (var st = conn.createStatement();
                 var rs = st.executeQuery("PRAGMA user_version")) {
                return rs.next() ? rs.getInt(1) : -1;
            }
        });
        assertEquals(DbUtil.SCHEMA_VERSION, version);
        assertTrue(DbUtil.SCHEMA_VERSION >= DbUtil.BASELINE_VERSION + 1);
    }

    @Test
    void initDatabaseShouldBeIdempotent() {
        assertDoesNotThrow(() -> DbUtil.getInstance().initDatabase());
        assertDoesNotThrow(() -> DbUtil.getInstance().initDatabase());
        assertEquals(1, UserDao.getInstance().findAll().size());
    }

    @Test
    void foreignKeysShouldBeEnabled() {
        Integer fk = DbUtil.getInstance().executeInTransaction(conn -> {
            try (var st = conn.createStatement();
                 var rs = st.executeQuery("PRAGMA foreign_keys")) {
                return rs.next() ? rs.getInt(1) : -1;
            }
        });
        assertEquals(1, fk, "外键约束必须开启，否则级联删除失效");
    }

    // ==================== 事务原子性 ====================

    @Test
    void transactionShouldRollBackOnFailure() {
        int before = AnswerRecordDao.getInstance().countByUser(userId);

        assertThrows(IllegalStateException.class, () ->
                DbUtil.getInstance().runInTransaction(conn -> {
                    AnswerRecordDao.getInstance().insert(
                            new AnswerRecord(userId, questionId, "B", true, 1000));
                    throw new IllegalStateException("模拟中途失败");
                }));

        assertEquals(before, AnswerRecordDao.getInstance().countByUser(userId),
                "事务失败后不应留下任何答题记录");
    }

    @Test
    void transactionShouldCommitWhenSuccessful() {
        int before = AnswerRecordDao.getInstance().countByUser(userId);

        DbUtil.getInstance().executeInTransaction(conn -> {
            AnswerRecordDao.getInstance().insert(new AnswerRecord(userId, questionId, "B", true, 1000));
            AnswerRecordDao.getInstance().insert(new AnswerRecord(userId, questionId, "C", false, 2000));
            return null;
        });

        assertEquals(before + 2, AnswerRecordDao.getInstance().countByUser(userId));
    }

    @Test
    void nestedTransactionShouldUseSavepoint() {
        DbUtil.getInstance().executeInTransaction(outer -> {
            AnswerRecordDao.getInstance().insert(new AnswerRecord(userId, questionId, "B", true, 10));

            // 内层失败只回滚内层
            assertThrows(RuntimeException.class, () ->
                    DbUtil.getInstance().runInTransaction(inner -> {
                        AnswerRecordDao.getInstance().insert(
                                new AnswerRecord(userId, questionId, "A", false, 20));
                        throw new RuntimeException("内层失败");
                    }));
            return null;
        });

        List<AnswerRecord> records = AnswerRecordDao.getInstance().findByUserId(userId);
        assertEquals(1, records.size(), "外层已提交的记录应保留，内层记录应回滚");
        assertEquals("B", records.get(0).getUserAnswer());
    }

    @Test
    void transactionShouldReturnComputedValue() {
        int count = DbUtil.getInstance().executeInTransaction(conn -> 42);
        assertEquals(42, count);
    }

    // ==================== 错题本 UPSERT 并发安全 ====================

    @Test
    void addOrUpdateShouldIncrementWrongCountOnSameRow() {
        WrongQuestionDao dao = WrongQuestionDao.getInstance();
        dao.addOrUpdate(userId, questionId);
        dao.addOrUpdate(userId, questionId);
        dao.addOrUpdate(userId, questionId);

        List<WrongQuestion> wrongs = dao.findByUserId(userId);
        assertEquals(1, wrongs.size(), "同一题不应产生多条错题记录");
        assertEquals(3, wrongs.get(0).getWrongCount());
        assertEquals(0, wrongs.get(0).getMasteryLevel());
    }

    @Test
    void improveMasteryShouldCapAtLevelThree() {
        WrongQuestionDao dao = WrongQuestionDao.getInstance();
        dao.addOrUpdate(userId, questionId);
        for (int i = 0; i < 5; i++) {
            dao.improveMastery(userId, questionId);
        }
        List<WrongQuestion> wrongs = dao.findByUserId(userId);
        assertEquals(3, wrongs.get(0).getMasteryLevel());
        assertNotNull(wrongs.get(0).getResolvedAt(), "达到 3 级应记录掌握时间");
    }

    @Test
    void concurrentAddOrUpdateShouldNotCreateDuplicateRows() throws Exception {
        int threads = 8;
        int perThread = 5;
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(threads);
        AtomicInteger errors = new AtomicInteger();

        for (int t = 0; t < threads; t++) {
            new Thread(() -> {
                try {
                    start.await();
                    for (int i = 0; i < perThread; i++) {
                        WrongQuestionDao.getInstance().addOrUpdate(userId, questionId);
                    }
                } catch (Exception e) {
                    errors.incrementAndGet();
                } finally {
                    done.countDown();
                }
            }).start();
        }

        start.countDown();
        assertTrue(done.await(30, TimeUnit.SECONDS), "并发写入超时");
        assertEquals(0, errors.get(), "并发 UPSERT 不应抛异常（旧实现会因 UNIQUE 冲突失败）");

        List<WrongQuestion> wrongs = WrongQuestionDao.getInstance().findByUserId(userId);
        assertEquals(1, wrongs.size(), "并发下仍应只有一条错题记录");
        assertEquals(threads * perThread, wrongs.get(0).getWrongCount());
    }

    @Test
    void summaryShouldReturnTotalAndUnresolvedInOneQuery() {
        WrongQuestionDao dao = WrongQuestionDao.getInstance();
        dao.addOrUpdate(userId, questionId);

        int[] summary = dao.summary(userId);
        assertEquals(1, summary[0]);
        assertEquals(1, summary[1]);

        dao.improveMastery(userId, questionId);
        dao.improveMastery(userId, questionId);
        dao.improveMastery(userId, questionId);

        summary = dao.summary(userId);
        assertEquals(1, summary[0]);
        assertEquals(0, summary[1], "掌握后应不再计入未掌握");
    }

    // ==================== 艾宾浩斯复习闭环 ====================

    @Test
    void scheduleAfterPracticeShouldCreateSinglePendingReminder() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, false);
        review.scheduleAfterPractice(userId, questionId, false);
        review.scheduleAfterPractice(userId, questionId, false);

        assertEquals(1, review.countPending(userId), "重复排期必须幂等，不能刷出多条提醒");

        ReviewReminder pending = ReviewReminderDao.getInstance().findPending(userId, questionId);
        assertNotNull(pending);
        assertEquals(1, pending.getReviewStage());
        assertEquals(LocalDate.now().plusDays(1).toString(), pending.getReviewDate());
    }

    @Test
    void completeReviewShouldAdvanceToNextStage() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);
        ReviewReminder stage1 = ReviewReminderDao.getInstance().findPending(userId, questionId);

        // 模拟第 1 阶段到期后复习并答对
        ReviewReminder next = review.completeReview(stage1, true);

        assertNotNull(next, "答对应排入下一阶段");
        assertEquals(2, next.getReviewStage());
        assertEquals(LocalDate.now().plusDays(ReviewReminder.getIntervalDays(2)).toString(),
                next.getReviewDate());

        // 旧提醒已标记完成，新的待复习提醒只有一条
        assertTrue(stage1.isReviewed() || ReviewReminderDao.getInstance()
                .findPending(userId, questionId).getReviewStage() == 2);
        assertEquals(1, review.countPending(userId));
    }

    @Test
    void completeReviewShouldWalkThroughAllSevenStages() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);

        int stage = 1;
        ReviewReminder current = ReviewReminderDao.getInstance().findPending(userId, questionId);
        while (current != null && stage < ReviewReminder.MAX_STAGE) {
            ReviewReminder next = review.completeReview(current, true);
            assertNotNull(next, "第 " + stage + " 阶段答对应继续排期");
            assertEquals(stage + 1, next.getReviewStage());
            assertEquals(LocalDate.now().plusDays(ReviewReminder.getIntervalDays(stage + 1)).toString(),
                    next.getReviewDate());
            stage = next.getReviewStage();
            current = next;
        }

        assertEquals(ReviewReminder.MAX_STAGE, stage, "应能一路推进到第 7 阶段");

        // 第 7 阶段完成后不再排期，记忆周期结束
        ReviewReminder afterLast = review.completeReview(current, true);
        assertNull(afterLast, "完成全部阶段后不应再排新的提醒");
        assertEquals(0, review.countPending(userId));
    }

    @Test
    void wrongAnswerDuringReviewShouldResetToStageOne() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);
        ReviewReminder stage1 = ReviewReminderDao.getInstance().findPending(userId, questionId);

        // 推进到第 3 阶段
        ReviewReminder stage2 = review.completeReview(stage1, true);
        ReviewReminder stage3 = review.completeReview(stage2, true);
        assertEquals(3, stage3.getReviewStage());

        // 第 3 阶段答错 → 回到第 1 阶段，次日重复习
        ReviewReminder next = review.completeReview(stage3, false);
        assertNull(next, "答错不排下一阶段");

        ReviewReminder pending = ReviewReminderDao.getInstance().findPending(userId, questionId);
        assertNotNull(pending);
        assertEquals(1, pending.getReviewStage());
        assertEquals(LocalDate.now().plusDays(1).toString(), pending.getReviewDate());
    }

    @Test
    void wrongAnswerInPracticeShouldResetPendingStage() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);
        ReviewReminder stage1 = ReviewReminderDao.getInstance().findPending(userId, questionId);
        ReviewReminder stage2 = review.completeReview(stage1, true);
        assertEquals(2, stage2.getReviewStage());

        // 练习中又答错 → 阶段归零重来
        review.scheduleAfterPractice(userId, questionId, false);
        ReviewReminder pending = ReviewReminderDao.getInstance().findPending(userId, questionId);
        assertEquals(1, pending.getReviewStage());
        assertEquals(LocalDate.now().plusDays(1).toString(), pending.getReviewDate());
        assertEquals(1, review.countPending(userId));
    }

    @Test
    void dueRemindersShouldBeListedAndCounted() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);
        ReviewReminder pending = ReviewReminderDao.getInstance().findPending(userId, questionId);

        // 手动把复习日期改到今天之前，模拟到期
        ReviewReminderDao.getInstance().resetToStage(pending.getReminderId(), 1,
                LocalDate.now().minusDays(1).toString());

        assertEquals(1, review.countDue(userId));
        assertEquals(1, review.findDue(userId, 10).size());
    }

    @Test
    void purgeReviewedShouldKeepOnlyRecentRecords() {
        ReviewService review = ReviewService.getInstance();
        review.scheduleAfterPractice(userId, questionId, true);
        ReviewReminder r = ReviewReminderDao.getInstance().findPending(userId, questionId);
        review.completeReview(r, true); // 产生 1 条已复习 + 1 条待复习

        int purged = review.purgeReviewed(userId, 0);
        assertEquals(1, purged);
        assertEquals(1, review.countPending(userId), "待复习记录不应被清理");
    }

    @Test
    void shutdownShouldReleaseDbLockSoExitHookCanAcquireIt() {
        DbUtil db = DbUtil.getInstance();

        // 连续关闭两次：第二次连接已为 null，必须仍然安全
        db.shutdown();
        db.shutdown();

        assertEquals(0, db.getDbLock().getHoldCount(),
                "shutdown 后锁持有计数必须归零");
        assertTrue(db.getDbLock().tryLock(),
                "shutdown 漏放 dbLock 会让 JVM 退出钩子永久 park，进程无法结束");
        db.getDbLock().unlock();
    }

    @Test
    void shutdownShouldBeFollowedBySuccessfulReopen() {
        DbUtil db = DbUtil.getInstance();
        db.shutdown();
        // 关闭后再次访问应能自动重连（例如退出钩子与正常流程竞争时）
        assertNotNull(UserDao.getInstance().findById(userId));
    }

    // ==================== 连续打卡 ====================

    @Test
    void streakShouldCountConsecutiveDaysOnly() {
        DailyPlanDao dao = DailyPlanDao.getInstance();
        insertCompletedPlan(dao, LocalDate.now().minusDays(2));
        insertCompletedPlan(dao, LocalDate.now().minusDays(1));
        insertCompletedPlan(dao, LocalDate.now());

        assertEquals(3, dao.countStreak(userId), "连续三天完成应为 3");
        assertEquals(3, dao.countCompletedDays(userId, 30));
    }

    @Test
    void streakShouldBreakOnGapDay() {
        DailyPlanDao dao = DailyPlanDao.getInstance();
        insertCompletedPlan(dao, LocalDate.now().minusDays(3));
        // 前天空缺
        insertCompletedPlan(dao, LocalDate.now().minusDays(1));
        insertCompletedPlan(dao, LocalDate.now());

        assertEquals(2, dao.countStreak(userId), "中间断档必须中断连续计数");
        assertEquals(3, dao.countCompletedDays(userId, 30), "近30天完成天数仍为 3");
    }

    @Test
    void streakShouldNotBeZeroBeforeTodayCheckIn() {
        DailyPlanDao dao = DailyPlanDao.getInstance();
        insertCompletedPlan(dao, LocalDate.now().minusDays(2));
        insertCompletedPlan(dao, LocalDate.now().minusDays(1));

        assertEquals(2, dao.countStreak(userId), "今天还没打卡不应把连续记录清零");
    }

    @Test
    void streakShouldBeZeroWithoutAnyCompletedPlan() {
        assertEquals(0, DailyPlanDao.getInstance().countStreak(userId));
        assertEquals(0, DailyPlanDao.getInstance().countCompletedDays(userId, 30));
    }

    @Test
    void increaseActualCountShouldMarkCompletedAtomically() {
        DailyPlanDao dao = DailyPlanDao.getInstance();
        DailyPlan plan = new DailyPlan(userId, LocalDate.now(), 3);
        int planId = dao.insert(plan);

        dao.increaseActualCount(planId, 2);
        assertFalse(dao.findToday(userId).get(0).isCompleted());
        assertEquals(2, dao.findToday(userId).get(0).getActualCount());

        dao.increaseActualCount(planId, 1);
        assertTrue(dao.findToday(userId).get(0).isCompleted());
        assertEquals(3, dao.findToday(userId).get(0).getActualCount());
    }

    // ==================== 批量查询（N+1 修复） ====================

    @Test
    void findByIdsShouldReturnAllQuestionsInOneQuery() {
        int id2 = QuestionDao.getInstance().insert(new ChoiceQuestion(
                subjectId, 2, "第二题", "a", "b", "c", "d", "A"));
        int id3 = QuestionDao.getInstance().insert(new ChoiceQuestion(
                subjectId, 4, "第三题", "a", "b", "c", "d", "C"));

        Map<Integer, Question> map = QuestionDao.getInstance().findByIds(List.of(questionId, id2, id3, 99999));
        assertEquals(3, map.size(), "不存在的 ID 应被忽略");
        assertEquals("第二题", map.get(id2).getContent());
        assertEquals("第三题", map.get(id3).getContent());
    }

    @Test
    void findByIdsWithEmptyInputShouldReturnEmptyMap() {
        assertTrue(QuestionDao.getInstance().findByIds(List.of()).isEmpty());
        assertTrue(QuestionDao.getInstance().countBySubjects(List.of()).isEmpty());
    }

    @Test
    void countBySubjectsShouldReturnPerSubjectCounts() {
        Subject another = new Subject(userId, "英语", "第二科目", 100);
        int anotherId = SubjectDao.getInstance().insert(another);
        QuestionDao.getInstance().insert(new ChoiceQuestion(subjectId, 1, "政治第二题", "a", "b", "c", "d", "A"));
        QuestionDao.getInstance().insert(new ChoiceQuestion(anotherId, 1, "英语题", "a", "b", "c", "d", "A"));

        Map<Integer, Integer> counts = QuestionDao.getInstance()
                .countBySubjects(List.of(subjectId, anotherId));
        assertEquals(2, counts.get(subjectId));
        assertEquals(1, counts.get(anotherId));
    }

    @Test
    void statsBySubjectsShouldReturnTotalAndCorrect() {
        AnswerRecordDao dao = AnswerRecordDao.getInstance();
        DbUtil.getInstance().executeInTransaction(conn -> {
            dao.insert(new AnswerRecord(userId, questionId, "B", true, 100));
            dao.insert(new AnswerRecord(userId, questionId, "A", false, 200));
            dao.insert(new AnswerRecord(userId, questionId, "B", true, 300));
            return null;
        });

        Map<Integer, int[]> stats = dao.statsBySubjects(userId, List.of(subjectId));
        int[] stat = stats.get(subjectId);
        assertNotNull(stat);
        assertEquals(3, stat[0], "总答题数");
        assertEquals(2, stat[1], "正确数");
    }

    @Test
    void todayStatsShouldMatchIndividualCounts() {
        AnswerRecordDao dao = AnswerRecordDao.getInstance();
        dao.insert(new AnswerRecord(userId, questionId, "B", true, 100));
        dao.insert(new AnswerRecord(userId, questionId, "A", false, 100));

        int[] stats = dao.todayStats(userId);
        assertEquals(dao.countToday(userId), stats[0]);
        assertEquals(dao.countCorrectToday(userId), stats[1]);
        assertEquals(2, stats[0]);
        assertEquals(1, stats[1]);
    }

    // ==================== LIKE 通配符转义 ====================

    @Test
    void searchShouldEscapeLikeWildcards() {
        QuestionDao dao = QuestionDao.getInstance();
        dao.insert(new ChoiceQuestion(subjectId, 2, "100% 正确的说法", "a", "b", "c", "d", "A"));

        // "%" 应作为普通字符匹配，而不是匹配所有题目
        List<Question> byPercent = dao.search(subjectId, "%");
        assertEquals(1, byPercent.size(), "通配符 % 必须被转义");
        assertTrue(byPercent.get(0).getContent().contains("%"));

        // "_" 同理
        dao.insert(new ChoiceQuestion(subjectId, 2, "下划线_测试", "a", "b", "c", "d", "A"));
        assertEquals(1, dao.search(subjectId, "_").size());

        // 正常关键词仍可搜索
        assertFalse(dao.search(subjectId, "马克思主义").isEmpty());
        assertTrue(dao.search(subjectId, "不存在的关键词xyz").isEmpty());
    }

    @Test
    void escapeLikeShouldNotAlterPlainKeyword() {
        assertEquals("马克思主义", invokeEscapeLike("马克思主义"));
        assertEquals("100\\%", invokeEscapeLike("100%"));
        assertEquals("a\\_b", invokeEscapeLike("a_b"));
        assertEquals("", invokeEscapeLike(null));
    }

    // ==================== 用户与唯一约束 ====================

    @Test
    void duplicateUsernameShouldThrowDuplicateException() {
        User dup = new User("tester", PasswordUtil.hashPassword("another12"), "重复者");
        assertThrows(exception.DuplicateException.class, () -> UserDao.getInstance().insert(dup));
    }

    @Test
    void timestampsShouldSurviveRoundTrip() {
        User loaded = UserDao.getInstance().findById(userId);
        assertNotNull(loaded.getCreatedAt(), "created_at 应能正确解析为 LocalDateTime");

        AnswerRecordDao.getInstance().insert(new AnswerRecord(userId, questionId, "B", true, 500));
        AnswerRecord record = AnswerRecordDao.getInstance().findByUserId(userId).get(0);
        assertNotNull(record.getAnsweredAt());
    }

    // ==================== 辅助 ====================

    private void insertCompletedPlan(DailyPlanDao dao, LocalDate date) {
        DailyPlan plan = new DailyPlan(userId, date, 5);
        int planId = dao.insert(plan);
        dao.updateActualCount(planId, 5); // 达标 → is_completed = 1
        assertTrue(dao.findByDate(userId, date).get(0).isCompleted());
    }

    /** 通过反射调用 BaseDao 的 protected 静态方法 escapeLike */
    private static String invokeEscapeLike(String keyword) {
        try {
            var method = BaseDao.class.getDeclaredMethod("escapeLike", String.class);
            method.setAccessible(true);
            return (String) method.invoke(null, keyword);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
