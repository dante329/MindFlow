import dao.AnswerRecordDao;
import exception.BusinessException;
import exception.DataAccessException;
import exception.EndOfInputException;
import model.Question;
import model.Subject;
import model.User;
import service.PlanService;
import service.QuestionService;
import service.QuizService;
import service.SampleDataService;
import service.StatisticsService;
import service.SubjectService;
import service.UserService;
import service.WrongBookService;
import util.ConsoleUtil;
import util.DbUtil;
import util.LogUtil;
import util.PasswordUtil;

public class Main {
    private static final UserService USERS = UserService.getInstance();

    public static void main(String[] args) {
        if (System.getProperty("mindflow.log.level") == null) {
            LogUtil.setLevel(LogUtil.Level.ERROR);
        }
        try {
            DbUtil.getInstance().initDatabase();
            while (true) {
                try {
                    if (!(USERS.isLoggedIn() ? showMainMenu() : showAccountMenu())) {
                        break;
                    }
                } catch (EndOfInputException e) {
                    break;
                } catch (BusinessException e) {
                    ConsoleUtil.printError(e.getMessage());
                }
            }
        } catch (DataAccessException e) {
            ConsoleUtil.printError("无法读写学习记录：" + e.getMessage());
        } finally {
            DbUtil.getInstance().shutdown();
        }
    }

    private static boolean showAccountMenu() {
        ConsoleUtil.printHeader("MindFlow 考研复习");
        switch (ConsoleUtil.selectFromMenu("退出", "注册账号", "登录")) {
            case 0 -> { return false; }
            case 1 -> signIn(true);
            case 2 -> signIn(false);
        }
        return true;
    }

    private static void signIn(boolean register) {
        ConsoleUtil.printHeader(register ? "注册账号" : "登录");
        String username = ConsoleUtil.readLine("用户名");
        if (username.isEmpty()) {
            return;
        }
        if (register) {
            ConsoleUtil.printInfo("密码至少 6 位。");
        }
        String password = ConsoleUtil.readPassword("密码");
        if (register) {
            // 输完密码立即校验强度，不合格马上提示，不必等到填完考研信息才报错
            String policyError = PasswordUtil.checkPasswordPolicy(password);
            if (policyError != null) {
                throw new BusinessException(policyError);
            }
            if (!password.equals(ConsoleUtil.readPassword("再输一次密码"))) {
                throw new BusinessException("两次密码不同，请重新注册。");
            }
            String targetSchool = null;
            String targetMajor = null;
            Integer examYear = null;
            if ("y".equalsIgnoreCase(ConsoleUtil.readLine("是否现在填写考研目标信息？（y/n）"))) {
                targetSchool = ConsoleUtil.readLine("目标院校");
                targetMajor = ConsoleUtil.readLine("目标专业");
                examYear = ConsoleUtil.readInt("考试年份（如：2027）", 1000, 9999);
            }
            USERS.register(username, password, targetSchool, targetMajor, examYear);
        } else {
            USERS.login(username, password);
        }
        SampleDataService.getInstance().initIfEmpty();
        ConsoleUtil.printInfo(register ? "账号已注册，可以开始刷题。" : "已登录。");
    }

    private static boolean showMainMenu() {
        User user = USERS.getCurrentUser();
        int done = AnswerRecordDao.getInstance().countToday(user.getUserId());
        ConsoleUtil.printHeader("主菜单");
        System.out.printf("%s，今天已做 %d 题。%n", user.getNickname(), done);
        if (user.getExamDate() != null && !user.getExamDate().isBlank()) {
            System.out.println(USERS.getExamCountdown());
        }
        switch (ConsoleUtil.selectFromMenu("退出", "刷题", "错题本", "每日计划", "学习统计", "更多")) {
            case 0 -> { return false; }
            case 1 -> practice();
            case 2 -> wrongBook();
            case 3 -> dailyPlan();
            case 4 -> {
                StatisticsService.getInstance().showDashboard();
                if (ConsoleUtil.selectFromMenuWithBack(0, "最近答题记录") == 1) {
                    StatisticsService.getInstance().showRecentAnswers();
                }
            }
            case 5 -> more();
        }
        return true;
    }

    private static void practice() {
        Subject subject = SubjectService.getInstance().selectSubject();
        if (subject == null) {
            return;
        }
        ConsoleUtil.printHeader("刷题方式");
        int mode = ConsoleUtil.selectFromMenuWithBack(1, "随机刷题", "只做未做题", "按题型练习");
        if (mode == 0) {
            return;
        }
        Question.Type type = null;
        if (mode == 3) {
            int typeChoice = ConsoleUtil.selectFromMenuWithBack("选择题", "判断题", "填空题");
            if (typeChoice == 0) {
                return;
            }
            type = Question.Type.values()[typeChoice - 1];
        }
        int count = questionCount();
        if (count > 0) {
            QuizService quiz = QuizService.getInstance();
            switch (mode) {
                case 1 -> quiz.startPractice(subject.getSubjectId(), count);
                case 2 -> quiz.startUnansweredPractice(subject.getSubjectId(), count);
                case 3 -> quiz.startPracticeByType(subject.getSubjectId(), type, count);
            }
            ConsoleUtil.pause();
        }
    }

    private static void wrongBook() {
        ConsoleUtil.printHeader("错题本");
        switch (ConsoleUtil.selectFromMenuWithBack("查看错题", "重做错题")) {
            case 1 -> {
                WrongBookService.getInstance().listWrongQuestions();
            }
            case 2 -> {
                int count = questionCount();
                if (count > 0) {
                    QuizService.getInstance().redoWrongQuestions(count);
                    ConsoleUtil.pause();
                }
            }
        }
    }

    private static int questionCount() {
        return ConsoleUtil.readInt("做几题？输入 0 返回", 0, 100, 5);
    }

    private static void dailyPlan() {
        PlanService plans = PlanService.getInstance();
        plans.showTodayPlan();
        System.out.println(USERS.getExamCountdown());
        switch (ConsoleUtil.selectFromMenuWithBack("设置今日目标", "查看最近 7 天", "设置考试日期")) {
            case 1 -> {
                int count = ConsoleUtil.readInt("今天想做几题？输入 0 返回", 0, 500);
                if (count > 0) {
                    plans.setTodayTarget(count);
                }
            }
            case 2 -> {
                plans.showRecentPlans(7);
                ConsoleUtil.pause();
            }
            case 3 -> {
                String date = ConsoleUtil.readLine("考试日期（如 2027-12-25，输入 0 清除，回车返回）");
                if (!date.isEmpty()) {
                    USERS.setExamDate("0".equals(date) ? null : date);
                }
            }
        }
    }

    private static void more() {
        ConsoleUtil.printHeader("更多");
        switch (ConsoleUtil.selectFromMenuWithBack("题库", "我的科目", "账号管理", "导出统计", "退出登录")) {
            case 1 -> questions();
            case 2 -> subjects();
            case 3 -> accountManagement();
            case 4 -> StatisticsService.getInstance().exportReport();
            case 5 -> USERS.logout();
        }
    }

    private static void questions() {
        Subject subject = SubjectService.getInstance().selectSubject();
        if (subject == null) {
            return;
        }
        int subjectId = subject.getSubjectId();
        QuestionService questions = QuestionService.getInstance();
        ConsoleUtil.printHeader(subject.getName() + "题库");
        switch (ConsoleUtil.selectFromMenuWithBack("查看题目", "添加题目", "搜索题目")) {
            case 1 -> questions.listQuestions(subjectId);
            case 2 -> {
                // 中途取消添加时直接回上级菜单，不再多一次「按回车返回」
                if (!questions.addQuestionInteractive(subjectId)) {
                    return;
                }
            }
            case 3 -> {
                String keyword = ConsoleUtil.readLine("搜索关键词");
                if (keyword.isEmpty()) {
                    return;
                }
                var results = questions.searchQuestions(subjectId, keyword);
                System.out.println("找到 " + results.size() + " 道题。");
                for (var question : results) {
                    System.out.printf("  %s  %s%n", question.getQuestionType().getDisplayName(), question.getContent());
                }
            }
            default -> { return; }
        }
        ConsoleUtil.pause();
    }

    private static void subjects() {
        SubjectService subjects = SubjectService.getInstance();
        subjects.displaySubjects();
        if (ConsoleUtil.selectFromMenuWithBack("添加科目") == 1) {
            String name = ConsoleUtil.readLine("科目名称（直接回车返回）");
            if (!name.isEmpty()) {
                subjects.addSubject(name, "", ConsoleUtil.readInt("满分", 1, 500, 150));
            }
        }
    }

    private static void accountManagement() {
        User user = USERS.getCurrentUser();
        ConsoleUtil.printHeader("账号管理");
        System.out.println("用户名：" + user.getUsername());
        System.out.println("昵称：" + user.getNickname());
        System.out.println("目标院校：" + displayValue(user.getTargetSchool()));
        System.out.println("目标专业：" + displayValue(user.getTargetMajor()));
        System.out.println("考试年份：" + (user.getExamYear() == null ? "未填写" : user.getExamYear()));
        System.out.println("考试日期：" + displayValue(user.getExamDate()));
        switch (ConsoleUtil.selectFromMenuWithBack("修改个人信息", "修改密码", "删除账号")) {
            case 1 -> USERS.updateProfile(
                    keepIfBlank(ConsoleUtil.readLine("新昵称（直接回车保留）"), user.getNickname()),
                    keepIfBlank(ConsoleUtil.readLine("目标院校（直接回车保留）"), user.getTargetSchool()),
                    keepIfBlank(ConsoleUtil.readLine("目标专业（直接回车保留）"), user.getTargetMajor()),
                    readExamYear(user.getExamYear()),
                    keepIfBlank(ConsoleUtil.readLine("考试日期（如 2027-12-25，直接回车保留）"), user.getExamDate()));
            case 2 -> {
                String oldPassword = ConsoleUtil.readPassword("原密码");
                String newPassword = ConsoleUtil.readPassword("新密码（至少 6 位）");
                if (!newPassword.equals(ConsoleUtil.readPassword("再输一次新密码"))) {
                    throw new BusinessException("两次密码不同。");
                }
                USERS.changePassword(oldPassword, newPassword);
            }
            case 3 -> deleteAccount();
        }
    }

    private static void deleteAccount() {
        ConsoleUtil.printInfo("删除账号后，该账号的题库和学习记录也会删除，无法恢复。");
        String password = ConsoleUtil.readPassword("输入当前密码确认删除（直接回车取消）");
        if (password.isEmpty()) {
            return;
        }
        USERS.deleteCurrentAccount(password);
        ConsoleUtil.printSuccess("账号已删除。");
    }

    private static Integer readExamYear(Integer currentYear) {
        while (true) {
            String value = ConsoleUtil.readLine("考试年份（如：2027，直接回车保留，输入 0 清除）");
            if (value.isEmpty()) {
                return currentYear;
            }
            if ("0".equals(value)) {
                return null;
            }
            if (value.matches("[0-9]{4}")) {
                int year = Integer.parseInt(value);
                if (year >= 1000) {
                    return year;
                }
            }
            ConsoleUtil.printError("考试年份需为四位数字，例如 2027。");
        }
    }

    private static String displayValue(String value) {
        return value == null || value.isBlank() ? "未填写" : value;
    }

    private static String keepIfBlank(String value, String previous) {
        return value.isEmpty() ? previous : value;
    }
}
