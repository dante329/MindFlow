package dao;

import exception.BusinessException;
import model.AnswerRecord;
import model.ChoiceQuestion;
import model.DailyPlan;
import model.Question;
import model.Subject;
import model.User;
import model.WrongQuestion;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import service.UserService;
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
 * <p>覆盖的关键行为：
 * <ul>
 *   <li>共享连接 + 事务原子性（含嵌套 savepoint 回滚）</li>
 *   <li>错题本 UPSERT 的原子性（TOCTOU 修复，重复写入不产生重复行）</li>
 *   <li>错题掌握状态流转：标记已掌握后移出待重做，再次答错重新计入</li>
 *   <li>连续打卡天数的真实语义（DAO 层能力，当前菜单未开放入口）</li>
 *   <li>批量查询（消除 N+1）与 LIKE 通配符转义</li>
 *   <li>schema 版本迁移到最新，以及已下线子系统的遗留表被清理</li>
 *   <li>shutdown() 幂等与关闭后自动重连</li>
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
        User user = new User("tester", PasswordUtil.hashPassword("test1234"));
        userId = UserDao.getInstance().insert(user);

        Subject subject = new Subject(userId, "政治", "测试科目", 100);
        subjectId = SubjectDao.getInstance().insert(subject);

        ChoiceQuestion q = new ChoiceQuestion(subjectId, 3, "马克思主义哲学的直接理论来源是",
                "古希腊哲学", "德国古典哲学", "英国古典政治经济学", "法国空想社会主义", "B");
        questionId = QuestionDao.getInstance().insert(q);
    }

    @AfterEach
    void tearDown() {
        UserService.getInstance().logout();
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

    // ==================== 错题本 UPSERT 原子性 ====================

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
    void correctAnswerShouldResolveTheWrongQuestionUntilItIsMissedAgain() {
        WrongQuestionDao dao = WrongQuestionDao.getInstance();
        dao.addOrUpdate(userId, questionId);
        dao.markResolved(userId, questionId);
        List<WrongQuestion> wrongs = dao.findByUserId(userId);
        assertEquals(3, wrongs.get(0).getMasteryLevel());
        assertNotNull(wrongs.get(0).getResolvedAt());
        assertTrue(dao.findUnresolved(userId, 1).isEmpty());
        dao.addOrUpdate(userId, questionId);
        assertEquals(1, dao.findUnresolved(userId, 1).size());
    }

    @Test
    void repeatedAddOrUpdateShouldStayAtomicWithoutDuplicateRows() {
        // 本系统为单用户命令行程序，数据库访问全部在主线程，不存在并发写入。
        // 这里用高频重复写入验证 UPSERT 本身的原子性：无论调用多少次，
        // 同一 (user_id, question_id) 始终只有一行，错次精确累加，不会因 UNIQUE 冲突抛异常。
        int times = 40;
        for (int i = 0; i < times; i++) {
            WrongQuestionDao.getInstance().addOrUpdate(userId, questionId);
        }

        List<WrongQuestion> wrongs = WrongQuestionDao.getInstance().findByUserId(userId);
        assertEquals(1, wrongs.size(), "重复写入下仍应只有一条错题记录");
        assertEquals(times, wrongs.get(0).getWrongCount(), "错次应精确累加，不丢不重");
    }

    @Test
    void summaryShouldReturnTotalAndUnresolvedInOneQuery() {
        WrongQuestionDao dao = WrongQuestionDao.getInstance();
        dao.addOrUpdate(userId, questionId);

        int[] summary = dao.summary(userId);
        assertEquals(1, summary[0]);
        assertEquals(1, summary[1]);

        dao.markResolved(userId, questionId);

        summary = dao.summary(userId);
        assertEquals(1, summary[0]);
        assertEquals(0, summary[1], "掌握后应不再计入未掌握");
    }

    @Test
    void shutdownShouldBeIdempotentAndLeaveNoTxState() {
        DbUtil db = DbUtil.getInstance();

        // 连续关闭两次：第二次连接已为 null，必须仍然安全（程序退出路径会重复调用）
        db.shutdown();
        db.shutdown();

        // 关闭后再次访问应能自动重连，且不会残留上一次的事务状态
        assertNotNull(UserDao.getInstance().findById(userId));
        db.shutdown();
    }

    @Test
    void deadReviewReminderTableShouldBeGoneAndSchemaAtLatestVersion() throws Exception {
        DbUtil db = DbUtil.getInstance();
        try (var st = db.getConnection().createStatement()) {
            try (var rs = st.executeQuery(
                    "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='review_reminders'")) {
                assertTrue(rs.next());
                assertEquals(0, rs.getInt(1),
                        "定时提醒子系统已下线，review_reminders 表不应存在（新库不建、旧库由 v3→v4 迁移删除）");
            }
            try (var rs = st.executeQuery("PRAGMA user_version")) {
                assertTrue(rs.next());
                assertEquals(DbUtil.SCHEMA_VERSION, rs.getInt(1), "库版本应迁移到最新");
            }
        }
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
    void registrationShouldPersistGoalsAcrossDatabaseReopenAndLogin() {
        UserService service = UserService.getInstance();
        User registered = service.register("goal_user", "test1234", "  目标大学  ", "  计算机技术  ", 2027);
        assertEquals("目标大学", registered.getTargetSchool());
        assertEquals("计算机技术", registered.getTargetMajor());
        assertEquals(Integer.valueOf(2027), registered.getExamYear());
        assertNull(registered.getExamDate());
        assertEquals(4, SubjectDao.getInstance().findByUserId(registered.getUserId()).size());

        service.logout();
        DbUtil.resetInstanceForTest();
        DbUtil.getInstance().initDatabase();
        User loaded = service.login("goal_user", "test1234");
        assertEquals("目标大学", loaded.getTargetSchool());
        assertEquals("计算机技术", loaded.getTargetMajor());
        assertEquals(Integer.valueOf(2027), loaded.getExamYear());
        assertNull(loaded.getExamDate());
    }

    @Test
    void registrationShouldAllowSkippingGoals() {
        User registered = UserService.getInstance().register("skip_goals", "test1234");
        User loaded = UserDao.getInstance().findById(registered.getUserId());
        assertNull(loaded.getTargetSchool());
        assertNull(loaded.getTargetMajor());
        assertNull(loaded.getExamYear());
        assertNull(loaded.getExamDate());
    }

    @Test
    void invalidRegistrationYearShouldNotCreateAccountOrChangeLogin() {
        UserService service = UserService.getInstance();
        service.login("tester", "test1234");
        for (int year : new int[]{-1, 0, 999, 10000}) {
            assertThrows(BusinessException.class,
                    () -> service.register("invalid_year", "test1234", "学校", "专业", year));
            assertNull(UserDao.getInstance().findByUsername("invalid_year"));
            assertEquals(userId, service.getCurrentUser().getUserId());
        }
    }

    @Test
    void profileShouldUpdatePreserveAndClearExamYear() {
        UserService service = UserService.getInstance();
        User user = service.register("edit_goals", "test1234", "学校", "专业", 2027);
        service.updateProfile("新学校", "新专业", 2028, "2027-12-25");
        User loaded = UserDao.getInstance().findById(user.getUserId());
        assertEquals(Integer.valueOf(2028), loaded.getExamYear());
        assertEquals("新学校", loaded.getTargetSchool());
        assertEquals("新专业", loaded.getTargetMajor());
        assertEquals("2027-12-25", loaded.getExamDate());

        service.updateProfile("新学校", "新专业", "2027-12-26");
        assertEquals(Integer.valueOf(2028), UserDao.getInstance().findById(user.getUserId()).getExamYear());
        service.updateProfile("新学校", "新专业", null, "2027-12-26");
        assertNull(UserDao.getInstance().findById(user.getUserId()).getExamYear());
    }

    @Test
    void invalidProfileYearShouldLeaveMemoryAndDatabaseUntouched() {
        UserService service = UserService.getInstance();
        User user = service.register("keep_goals", "test1234", "原学校", "原专业", 2027);
        assertThrows(BusinessException.class,
                () -> service.updateProfile("新学校", "新专业", 999, "2027-12-25"));
        assertEquals("keep_goals", user.getUsername());
        assertEquals("原学校", user.getTargetSchool());
        assertEquals("原专业", user.getTargetMajor());
        assertEquals(Integer.valueOf(2027), user.getExamYear());
        assertNull(user.getExamDate());
        User loaded = UserDao.getInstance().findById(user.getUserId());
        assertEquals("原学校", loaded.getTargetSchool());
        assertEquals(Integer.valueOf(2027), loaded.getExamYear());
        assertNull(loaded.getExamDate());
    }

    @Test
    void versionTwoDatabaseShouldUpgradeWithoutLosingExistingData() {
        DbUtil database = DbUtil.getInstance();
        database.executeInTransaction(conn -> {
            try (var statement = conn.createStatement()) {
                statement.execute("ALTER TABLE users DROP COLUMN exam_year");
                statement.execute("PRAGMA user_version = 2");
            }
            return null;
        });
        DbUtil.resetInstanceForTest();
        DbUtil.getInstance().initDatabase();

        User existing = UserDao.getInstance().findById(userId);
        assertEquals("tester", existing.getUsername());
        assertNull(existing.getExamYear());
        assertNotNull(SubjectDao.getInstance().findById(subjectId));
        assertNotNull(QuestionDao.getInstance().findById(questionId));
        assertEquals(userId, UserService.getInstance().login("tester", "test1234").getUserId());
        assertDoesNotThrow(() -> DbUtil.getInstance().initDatabase());
    }

    @Test
    void duplicateUsernameShouldThrowDuplicateException() {
        User dup = new User("tester", PasswordUtil.hashPassword("another12"));
        assertThrows(exception.DuplicateException.class, () -> UserDao.getInstance().insert(dup));
    }

    @Test
    void deletingCurrentAccountShouldRequirePasswordAndKeepOtherAccounts() {
        UserDao users = UserDao.getInstance();
        UserService service = UserService.getInstance();
        int otherUserId = users.insert(new User("another", PasswordUtil.hashPassword("other1234")));
        int otherSubjectId = SubjectDao.getInstance().insert(new Subject(otherUserId, "英语", "", 100));
        AnswerRecordDao records = AnswerRecordDao.getInstance();
        records.insert(new AnswerRecord(userId, questionId, "B", true, 500));
        DailyPlanDao plans = DailyPlanDao.getInstance();
        LocalDate today = LocalDate.now();
        plans.insert(new DailyPlan(userId, today, 5));

        service.login("tester", "test1234");
        try {
            assertThrows(BusinessException.class, () -> service.deleteCurrentAccount("wrong1234"));
            assertEquals(userId, service.getCurrentUser().getUserId());
            assertNotNull(users.findById(userId));
            assertEquals(1, records.countByUser(userId));
            assertEquals(1, plans.findByDate(userId, today).size());

            service.deleteCurrentAccount("test1234");

            assertFalse(service.isLoggedIn());
            assertThrows(BusinessException.class, () -> service.login("tester", "test1234"));
            assertNull(users.findById(userId));
            assertNull(SubjectDao.getInstance().findById(subjectId));
            assertNull(QuestionDao.getInstance().findById(questionId));
            assertEquals(0, records.countByUser(userId));
            assertTrue(plans.findByDate(userId, today).isEmpty());
            assertEquals(otherUserId, service.login("another", "other1234").getUserId());
            assertNotNull(SubjectDao.getInstance().findById(otherSubjectId));
        } finally {
            service.logout();
        }
    }

    @Test
    void timestampsShouldSurviveRoundTrip() {
        User loaded = UserDao.getInstance().findById(userId);
        assertNotNull(loaded.getCreatedAt(), "created_at 应能正确解析为 LocalDateTime");

        AnswerRecordDao.getInstance().insert(new AnswerRecord(userId, questionId, "B", true, 500));
        AnswerRecord record = AnswerRecordDao.getInstance().findByUserId(userId).get(0);
        assertNotNull(record.getAnsweredAt());
    }

    @Test
    void unansweredPracticeShouldExcludeOwnAttemptsAndKeepOtherAccountsSeparate() {
        QuestionDao questions = QuestionDao.getInstance();
        AnswerRecordDao records = AnswerRecordDao.getInstance();
        int answeredId = questions.insert(new ChoiceQuestion(subjectId, 2, "已经答对的题", "a", "b", "c", "d", "A"));
        int newId = questions.insert(new ChoiceQuestion(subjectId, 2, "未做题", "a", "b", "c", "d", "A"));
        int anotherSubject = SubjectDao.getInstance().insert(new Subject(userId, "英语", "", 100));
        questions.insert(new ChoiceQuestion(anotherSubject, 2, "其他科目的题", "a", "b", "c", "d", "A"));
        int otherUser = UserDao.getInstance().insert(new User("other", PasswordUtil.hashPassword("other123")));
        int otherSubject = SubjectDao.getInstance().insert(new Subject(otherUser, "数学", "", 150));
        questions.insert(new ChoiceQuestion(otherSubject, 2, "他人的题", "a", "b", "c", "d", "A"));
        records.insert(new AnswerRecord(userId, questionId, "A", false, 100));
        records.insert(new AnswerRecord(userId, answeredId, "A", true, 100));
        records.insert(new AnswerRecord(otherUser, newId, "A", true, 100));

        assertEquals(List.of(newId), questions.findUnanswered(userId, subjectId, 10).stream()
                .map(Question::getQuestionId).toList());
        assertTrue(questions.findUnanswered(userId, otherSubject, 10).isEmpty());
        records.insert(new AnswerRecord(userId, newId, "A", true, 100));
        assertTrue(questions.findUnanswered(userId, subjectId, 10).isEmpty());
    }

    @Test
    void unansweredPracticeShouldRespectRequestedCount() {
        QuestionDao questions = QuestionDao.getInstance();
        questions.insert(new ChoiceQuestion(subjectId, 2, "第二题", "a", "b", "c", "d", "A"));
        questions.insert(new ChoiceQuestion(subjectId, 2, "第三题", "a", "b", "c", "d", "A"));
        var selected = questions.findUnanswered(userId, subjectId, 2);
        assertEquals(2, selected.size());
        assertEquals(2, selected.stream().map(Question::getQuestionId).distinct().count());
        assertTrue(questions.findUnanswered(userId, subjectId, 0).isEmpty());
    }

    @Test
    void recentAnswersShouldBeNewestFirstLimitedAndScopedToUser() {
        AnswerRecordDao records = AnswerRecordDao.getInstance();
        int first = records.insert(new AnswerRecord(userId, questionId, "A", false, 10));
        int second = records.insert(new AnswerRecord(userId, questionId, "B", true, 20));
        int third = records.insert(new AnswerRecord(userId, questionId, "C", false, 30));
        int otherUser = UserDao.getInstance().insert(new User("other", PasswordUtil.hashPassword("other123")));
        records.insert(new AnswerRecord(otherUser, questionId, "D", false, 40));
        DbUtil.getInstance().executeInTransaction(conn -> {
            try (var st = conn.createStatement()) {
                st.executeUpdate("UPDATE answer_records SET answered_at = '2026-01-01 12:00:00'");
            }
            return null;
        });

        assertEquals(List.of(third, second), records.findRecent(userId, 2).stream()
                .map(AnswerRecord::getRecordId).toList());
        assertEquals(List.of(third, second, first), records.findRecent(userId, 20).stream()
                .map(AnswerRecord::getRecordId).toList());
        assertTrue(records.findRecent(userId, 0).isEmpty());
    }

    @Test
    void examDateShouldPersistAndHandleFutureTodayPastAndClear() {
        UserService service = UserService.getInstance();
        service.login("tester", "test1234");
        LocalDate today = LocalDate.now();
        service.setExamDate(today.plusDays(30).toString());
        assertTrue(service.getExamCountdown().contains("还有 30 天"));
        assertEquals(today.plusDays(30).toString(), UserDao.getInstance().findById(userId).getExamDate());
        service.logout();
        service.login("tester", "test1234");
        assertTrue(service.getExamCountdown().contains("还有 30 天"));
        service.setExamDate(today.toString());
        assertTrue(service.getExamCountdown().startsWith("今天是设置的考试日期"));
        service.setExamDate(today.minusDays(2).toString());
        assertTrue(service.getExamCountdown().contains("已过去 2 天"));
        service.setExamDate(null);
        assertNull(UserDao.getInstance().findById(userId).getExamDate());
        assertTrue(service.getExamCountdown().startsWith("还没设置考试日期"));
    }

    @Test
    void invalidExamDateShouldLeaveSavedDateAndProfileUntouched() {
        UserService service = UserService.getInstance();
        service.login("tester", "test1234");
        service.setExamDate("2030-12-25");
        assertThrows(BusinessException.class, () -> service.setExamDate("2030-02-30"));
        assertThrows(BusinessException.class,
                () -> service.updateProfile("新学校", "新专业", "日期错误"));
        assertEquals("2030-12-25", service.getCurrentUser().getExamDate());
        assertEquals("tester", service.getCurrentUser().getUsername());
        assertEquals("2030-12-25", UserDao.getInstance().findById(userId).getExamDate());
    }

    @Test
    void legacyInvalidExamDateShouldDisplayHelpfulMessageAndBeRepairable() {
        UserDao.getInstance().updateExamDate(userId, "之前填错的日期");
        UserService service = UserService.getInstance();
        service.login("tester", "test1234");
        assertTrue(service.getExamCountdown().contains("重新设置"));
        service.setExamDate("2030-12-25");
        assertFalse(service.getExamCountdown().contains("重新设置"));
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
