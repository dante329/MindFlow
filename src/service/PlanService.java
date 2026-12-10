package service;

import dao.AnswerRecordDao;
import dao.DailyPlanDao;
import model.DailyPlan;
import util.ConsoleUtil;
import util.DbUtil;

import java.time.LocalDate;

public class PlanService {
    private static final PlanService INSTANCE = new PlanService();
    private final DailyPlanDao plans = DailyPlanDao.getInstance();
    private final AnswerRecordDao answers = AnswerRecordDao.getInstance();

    public static PlanService getInstance() {
        return INSTANCE;
    }

    public void setTodayTarget(int target) {
        int userId = userId();
        DbUtil.getInstance().executeInTransaction(conn -> {
            var today = plans.findToday(userId);
            int done = answers.countToday(userId);
            if (today.isEmpty()) {
                int id = plans.insert(new DailyPlan(userId, LocalDate.now(), target));
                plans.updateActualCount(id, done);
            } else {
                plans.updateTarget(today.get(0).getPlanId(), target, done);
            }
            return null;
        });
        System.out.printf("今日目标已设为 %d 题。%n", target);
    }

    public void showTodayPlan() {
        int userId = userId();
        var today = plans.findToday(userId);
        int done = answers.countToday(userId);
        ConsoleUtil.printHeader("每日计划");
        if (today.isEmpty()) {
            System.out.printf("今天做了 %d 题，还没设置目标。%n", done);
        } else {
            System.out.printf("今天做了 %d 题，目标 %d 题。%n", done, today.get(0).getTargetCount());
        }
    }

    public void showRecentPlans(int days) {
        var recent = plans.findRecent(userId(), days);
        ConsoleUtil.printHeader("最近 " + days + " 天");
        if (recent.isEmpty()) {
            ConsoleUtil.printInfo("这几天还没有计划记录。");
        }
        for (DailyPlan plan : recent) {
            System.out.printf("  %s：完成 %d/%d 题%n", plan.getPlanDate(), plan.getActualCount(), plan.getTargetCount());
        }
    }

    private int userId() {
        return UserService.getInstance().getCurrentUser().getUserId();
    }
}
