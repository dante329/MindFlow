# MindFlow 文档更新事实清单（唯一权威口径）

本文件是本轮「课堂演示版精简」后所有文档必须对齐的事实。任何与此冲突的旧表述都要改掉。
精简前的完整版本已由维护者本地归档保存，文档一份都没删。

## 0. 本轮改动总览（⚠️ 数字以第 16、17 节为准，本节仅保留历史脉络）

- 代码规模：src 从 7707 行 / 53 文件精简后，现与 V2.0 对齐为 **6534 行 / 49 文件**；test **1955 行 / 12 文件**
- 测试：**总计 146 个用例，默认执行 144 + UI 2，全部通过**（旧文档里的 136 / 127 / 147 都是过期数字）
- schema 版本：**v3**（第 16 节权威口径；本节旧稿的 v4 已作废）
- 数据库表：**9 张**（第 16 节权威口径；本节旧稿的 8 张已作废）
- 平台：**macOS / Linux / Windows 三平台均可运行**，不是只能 Mac

## 1. 已彻底移除的东西（文档中不得再作为「现有功能」描述）

| 移除项 | 说明 |
|---|---|
| 艾宾浩斯遗忘曲线定时复习提醒 | 整个子系统下线：`ReviewReminderThread`、`ReviewService`、`ReviewReminderDao`、`ReviewReminder` 模型全部删除 |
| `review_reminders` 表 | 新库不再建表；旧库由 **v3→v4 迁移 `DROP TABLE IF EXISTS review_reminders`** 清理 |
| `src/thread/` 包 | 已不存在，项目里**没有任何后台线程/常驻调度线程** |
| `LoginAttemptGuard` 登录失败锁定/限流 | 已删除（课程作业、本地单机、无网络暴露面，不作为演示重点）。`AccountLockedException` 一并删除 |
| `DbUtil` 的全局 `ReentrantLock` | 已删除。`BaseDao` 不再 lock/unlock |
| `DbUtil` 的 `ThreadLocal` 事务状态 | 改为普通字段 `txConnection` / `txDepth`（单线程，无需线程隔离） |
| JVM shutdown hook 及其死锁规避逻辑 | 已删除。`Main` 只在 `finally` 里调一次 `DbUtil.shutdown()`，该方法幂等 |
| `DbUtil` 死 API | `close()` / `isManaged()` / `inTransaction()` / `executeUpdate()` 无调用方，已清理 |
| WAL 日志模式 | 改为 SQLite 默认 `DELETE`，**不再产生 `-wal` / `-shm` 侧车文件** |
| 双重检查锁单例 | `DbUtil.getInstance()` 改为 `static synchronized` 简单懒加载 |

**复习功能现在的口径**：复习由**错题本**驱动 —— 答错自动进错题本（原子 UPSERT 累计错次），
可标记「已掌握」（掌握度 0–3 级），重做时跳过已掌握题，再次答错重新计入。
不要再提「七阶段」「阶段推进」「每5分钟轮询」「到期任务」「daemon 线程工厂」「AtomicBoolean 运行标志」「OUTPUT_LOCK」。

## 2. 保留且必须准确描述的东西

- **事务语义完整保留**：`executeInTransaction(TxAction)` / `runInTransaction(TxVoid)`，
  嵌套调用用 **SAVEPOINT** 隔离，内层失败只回滚到保存点，外层照常提交。已实测验证。
- **连接复用**：进程内共享单个 SQLite 连接，`getConnection()` 在事务中返回事务绑定连接。
- **增量迁移**：`PRAGMA user_version` + `DbUtil.MIGRATIONS`，每步独立事务并写入新版本号，幂等、老库自动升级、**数据不丢**。
- **PBKDF2WithHmacSHA256**，**210,000 次迭代**，16 字节随机盐，格式 `pbkdf2-sha256$迭代数$盐$哈希`；
  兼容历史 SHA-256，登录成功后透明升级；`MessageDigest.isEqual` 常量时间比较。
- **密码策略：长度 6–128 个字符，只校验长度**（旧文档写「8–64」「至少8位」「必须同时含字母与数字」全部过期）。
  注册时输完密码**立即**校验强度并提示。
- **越权防护保留**：Service 层校验 `user_id` 归属。
- SQL 注入防护（全量 `PreparedStatement`）、LIKE 通配符转义（`ESCAPE '\'`）、
  错题原子 UPSERT、CSV 公式注入中和、导出文件名白名单净化、`DataAccessException` 隐藏 SQL 细节。
- **用户名枚举耗时均衡（假哈希）已不存在**，不要写这条防护。
- 设计模式仍在：单例、工厂（`QuestionFactory`）、策略（`GradingStrategy` + 三实现 + `GradingStrategyFactory`）、
  模板方法（`Question.formatDisplay()`、`BaseDao`）。

## 3. 数据库当前事实

8 张表：`users` / `subjects` / `knowledge_points` / `questions` / `answer_records` /
`wrong_questions` / `daily_plans` / `study_sessions`

PRAGMA：`foreign_keys=ON`、`journal_mode=DELETE`、`synchronous=FULL`、`busy_timeout=5000`

迁移表：

| 版本 | 变更 |
|---|---|
| v1 | `schema.sql` 基线建表 |
| v2 | 新增 `idx_answer_records_user_time` 复合索引（今日答题统计高频查询） |
| v3 | `users` 增加 `exam_year` 列（CHECK 1000–9999），注册时可填写并持久化考试年份 |
| v4 | `DROP TABLE IF EXISTS review_reminders`，清理下线子系统的遗留空表 |

注意：v1→v2 原先还包含 `review_reminders` 去重与 `uk_review_pending` 部分唯一索引，
**这两条已移除**（否则全新库迁移会因表不存在而报错）。`uk_review_pending` 索引已不存在。

`knowledge_points` 表与 `SubjectService` 的知识点方法**保留但菜单未开放完整入口**，
文档中应说明「不作为已交付功能介绍」，不要吹成完整知识点管理模块。

## 4. 示例题库

**121 道**示例题 = 选择题 70 + 判断题 36 + 填空题 15，覆盖政治 / 英语 / 数学 / 专业课。
首次使用自动导入。口径：**课程演示用示例题，不是官方真题库、未经专业审核**。
（本地 `mindflow.db` 里可能有 484 道，那是历史多次导入/手工添加的结果，不是代码内置数量。）

## 5. 菜单与交互（当前真实形态）

登录后主菜单 **5 项**：`1 刷题`、`2 错题本`、`3 每日计划`、`4 学习统计`、`5 更多`、`0 退出`。
「更多」子菜单：题库管理、科目管理、账号管理（改资料 / 改密码 / 删除账号）、导出报告。
未登录时菜单：`1 注册账号`、`2 登录`、`0 退出`。
所有菜单统一 **`[0]` 返回上一级**。

- 刷题：选科目后可「随机刷题」「只做未做题」「按题型练习（选择/判断/填空）」；每题显示用时；答完立即给对错与解析。
- 错题本：查看错题、看答案解析、标记已掌握；重做跳过已掌握，答错重新计入。
- 每日计划：设置考试日期（主菜单显示倒计时，手输如 `2027-12-25`，输入 0 清除）、今日目标题数、完成进度、查看最近 7 天。
  **连续打卡天数未在界面展示**：`DailyPlanDao.countStreak()` 在 DAO 层实现并有 4 项测试覆盖，但菜单没有入口，
  文档应写成「DAO 层已实现并有测试覆盖，界面入口未开放」，不要写成已交付的打卡面板功能。
- 学习统计：各科正确率、**最近 20 条**答题记录（可回看当时答案与解析）、CSV 导出到 `exports/`。
- 注册流程：用户名 → 密码（即时强度校验）→ 确认密码 → 询问是否填写考研目标信息（y 则依次填目标院校、目标专业、四位考试年份）。
- 主菜单显示「今天已做 N 题」与考试倒计时。

## 6. 密码输入：三环境自适应（新增能力，要写进文档）

| 环境 | 行为 | 实现 |
|---|---|---|
| 系统终端（Mac Terminal/iTerm、Linux tty、Windows PowerShell） | 逐字显示 `*`，支持退格 | `MaskedPassword`：Windows 走 PowerShell `[Console]::ReadKey`，Unix 走 `stty -echo -icanon` + `/dev/tty` |
| IDEA 等无系统控制台窗口 | 弹独立 Swing 密码框，避免明文回显 | `PasswordDialog`（`JPasswordField`） |
| 无控制台且无图形界面（纯 SSH 无 X11、CI） | 明确报错提示改用系统终端 | `GraphicsEnvironment.isHeadless()` |

`ConsoleUtil` 缓存 `System.console()` 并判空分流。**任何情况下都不明文回显密码。**
已在 macOS 真实伪终端下实测：注册全程显示 `********`，流程走通。

## 7. 构建与跨平台（新增能力，要写进文档）

| 平台 | 命令 |
|---|---|
| macOS / Linux | `./build.sh run` / `test` / `compile` / `clean`（默认动作 = 编译+测试） |
| Windows | 双击 `start.cmd`；或 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 run` |
| Windows 指定 JDK | `.\build.ps1 run -JdkHome "C:\path\to\jdk-21"` |

- `build.ps1` 动作集合与 `build.sh` 一致：`all`(默认) / `compile` / `test` / `run` / `clean`
- 两个脚本都强制 UTF-8（`-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8`），中文跨平台不乱码
- `build.ps1` 会校验 JDK ≥ 21、校验 `lib/` 依赖齐全、清理产物时防路径穿越与符号链接
- JUnit 的 `--class-path` 不展开 `lib/*`，两个脚本都显式列出每个 jar
- 依赖 jar 随仓库提供在 `lib/`：sqlite-jdbc 3.46.1.0、slf4j-api 2.0.16、slf4j-nop 2.0.16、junit-platform-console-standalone 1.10.3
- **SLF4J jar 是历史遗留，当前代码不依赖**，日志走手写 `util/LogUtil`
- 技术约束：只用 Java SE 21 标准库 + 原生 JDBC，无 Spring/MyBatis/连接池/Gson/jBCrypt/Maven/Gradle

## 8. 行尾与仓库卫生（新增）

- 新增 `.gitattributes`：`* text=auto eol=lf`；`.java/.sql/.md/.txt/.py/.sh/.json/.xml/.iml` 强制 LF；
  **`.cmd/.bat/.ps1` 强制 CRLF**（cmd.exe 需要）；jar/db/docx/pptx/png/zip 标记 binary 不转换
- 目的：消除 Mac↔Windows 协作时「整文件每行都改了」的假 diff
- `mindflow.db` 及 `-wal/-shm/-journal`、`exports/`、`*.docx`、`提交版/` 均在 `.gitignore` 中
- 换机：正常退出后整目录拷贝（含 `mindflow.db`）即可；因为改成 DELETE 日志模式，没有侧车文件残留
- 打包发别人时**不要带 `mindflow.db`**

## 9. 关键文件行数（⚠️ DbUtil/BaseDao/schema 部分已被第 16 节取代，以第 16 节为准）

- `src/Main.java` **307** 行（原 473）
- `src/util/ConsoleUtil.java` **125** 行（原 345；含三环境分流与无头提示修正）
- `src/util/DbUtil.java` ~~371 行~~ → **521 行**（已照抄 V2.0，见第 16 节）
- `src/dao/BaseDao.java` ~~222 行~~ → **242 行**（已照抄 V2.0，见第 16 节）
- 新增 `src/util/MaskedPassword.java` 123 行、`src/util/PasswordDialog.java` 79 行

## 10. 测试覆盖（总 146 项；⚠️ 明细以第 16 节为准）

- 策略判分：选择/判断/填空，含填空答案中的逗号、冒号、转义引号、`/`／`／` 等价答案、
  `(should)` 可选词、全角分号、空白归一化、数学括号不误伤
- 工厂：题型→实体映射
- 密码工具：PBKDF2 格式、旧 SHA-256 兼容、透明升级判定、长度策略
- JSON / 时间戳解析：边界与畸形输入
- 文件导出：公式注入中和、路径穿越净化、BOM 与 CSV 转义
- DAO 集成（`@TempDir` 临时库，不污染真实 db）：schema 版本与外键、事务提交/回滚/SAVEPOINT 嵌套、
  错题原子 UPSERT、连续打卡断档、批量查询消除 N+1、LIKE 转义、
  **8 线程 × 5 次并发 UPSERT 原子性**、**`shutdown()` 释放 dbLock 回归**（第 16 节口径）
- CLI 导航回归（MainNavigationTest，真子进程）与密码弹框行为（PasswordDialogTest，`@Tag("ui")`）
- 已删除的测试：`LoginAttemptGuardTest`（登录限流）、艾宾浩斯七阶段推进相关断言
- 运行方式：`./build.sh test`（默认 144）/ `./build.sh test-ui`（UI 2）；Windows 用 `build.ps1` 同名子命令

## 11. 端到端实测结论（可写进测试报告的验证章节）

在临时库上跑通完整业务链路，全部通过：
建库+迁移到 v4 → 注册（含院校/专业/考试年份）→ 登出 → 登录 → 导入 121 题 → 4 个科目 →
随机抽题 5 道 → 判分策略对正确答案判 true、乱答判 false → 错题 UPSERT 两次仍只有 1 行 →
今日答题 2 / 正确 1 → 标记已掌握后未掌握 0 → 设置考试日期得到倒计时 → 设置今日目标 →
事务内故意抛异常后记录数不变（回滚生效）→ 嵌套 SAVEPOINT 内层失败不影响外层 →
`shutdown()` 连调两次后再访问自动重连 → 删除账号后 users/answer_records/wrong_questions 全部级联清零。

旧库升级实测：`user_version=2`、4 个账号、484 道题、2 条答题记录的库，
用新代码打开后自动迁移到 v4，`exam_year` 列补齐，`review_reminders` 表被删除，
**4 个账号 / 484 道题 / 2 条记录全部保留**，且不再产生 `-wal`/`-shm` 文件。

## 12. 写作纪律

- 不要编造没实现的功能；不要把已删除的东西写成现存
- 提到「精简」时口径统一为：**为聚焦课堂讲解与现场演示，在保留全部核心功能的前提下移除了无对象的复杂度**
- 明确说明：登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围
- 所有数字（行数、题数、测试数、表数、版本号、迭代次数）必须与本清单一致
- 保持原有文档的章节结构、排版风格、字体设置不变，只改内容

## 13. 两条容易写错的事实（已核实，务必遵守）

1. **「按考研年份自动推算 12 月最后一个周六」的逻辑已不存在。**
   旧版 `ConsoleUtil`（345 行）里有 `calcLastSaturdayOfDecember` / `readExamDate`；
   组员重写后的 `ConsoleUtil`（现 125 行）已删除这些方法，全 `src/` 搜索无任何日期推算代码。
   当前真实行为：注册时可选填四位 `exam_year` 并持久化；**考试日期由用户在「每日计划 → 设置考试日期」手输**，
   主菜单据此显示倒计时。不要写「智能推算考试日期」「自动算出初试时间」。

2. **连续打卡天数未在界面展示**（见第 5 节）。`countStreak` 只在 DAO 与测试中存在。

3. **src/ 已处于最终稳定态**，不会再被回退。此前短暂出现的旧版 DbUtil/BaseDao/Main/schema
   是父 agent 为拆分语义 commit 做的临时两阶段还原，现已结束。当前权威行数：
   （本条为第二轮历史快照，已被第 16 节取代）当时：DbUtil 371、BaseDao 222、schema v4。
   **现行权威值见第 16 节**：DbUtil 521、BaseDao 242、schema.sql 149 行 / 9 表、v3、Main 307、ConsoleUtil 125、默认 144 测试全绿。

## 14. 吸收组员 V2.0 包的六项增量（2026-12-10 第二轮，已完成）

来源：`MindFlowV2.0(1).zip`（HEAD 仍为 346a7ba，全工作区未提交）。
**只挑增量，不接受其整体架构**——该包仍有孤儿锁/ThreadLocal、schema v3 与 review_reminders 死表、
WAL 侧车文件、无 README 与文档生成器，且**菜单没有任何退出路径**（只能 Ctrl+C）、
**密码输入一律弹 Swing 框**导致 MaskedPassword 成死代码、纯 SSH/无头无法登录。这些都不采纳。

已吸收并验证的六项：

1. **填空题判分健壮性**（`FillBlankGrading` 131 → 159 行，测试 16 → 21）：
   - 多空分隔符支持半角 `;` 与全角 `；`
   - 同一空等价答案分隔符支持半角 `/` 与全角 `／`
   - `(should) start` / `（should）attend` 同时接受省略 should 与保留 should 两种写法
   - 空白归一化：`[\s\p{Zs}]+` 折叠为单空格（含全角空格），`toLowerCase(Locale.ROOT)`
   - 答案展示列出全部等价写法并标注「任选一个」
   - **数学表达式括号不被误伤**（如 `f(x):x>0` 仍按整串比较，有专门用例守护）
2. **`MainNavigationTest`（新增 6 用例）**：真子进程驱动 CLI 的导航回归。
   断言按**本版本语义**重写（原包断言「无 0. 退出」与本项目不符；无昵称一项已随本轮对齐采纳）：
   认证菜单/主菜单 `0` 干净退出（退出码 0）、子菜单 `0` 返回上一级且进程存活、
   空输入提示「请输入数字。」后继续等待、账号一律用用户名展示（旧库 nickname 不影响界面）、EOF 优雅退出。
3. **`PasswordDialogTest`（新增 2 用例）**：弹框自动获得焦点、置顶且模态、echoChar 为 `*`、
   关闭窗口只取消本次输入不结束进程。**改为直接调用 `PasswordDialog.read`**，
   因为本项目 `ConsoleUtil.readPassword` 按环境分流，从真实终端跑测试会走 stty 分支而挂住。
   无图形界面时 `assumeFalse` 自动跳过。
4. **`PasswordDialog` 抢焦点改进**：`setAlwaysOnTop(true)` / `setAutoRequestFocus(true)` /
   `setLocationRelativeTo(null)`，`windowOpened` 里 `toFront()+requestFocus()`，
   新增 `windowActivated` 在窗口切回时把焦点还给密码框。
5. **`addQuestionInteractive` 返回 boolean**：选题型时返回或题干直接回车 → false，
   `Main.questions()` 据此直接回上级菜单，不再多一次「按回车返回」。
6. **启动说明大幅扩充**（17 行 → 约 130 行）：吸收其 IDEA/JDK 21 配置全流程
   （Project SDK / Module SDK / Sources Root / lib 依赖 / 运行配置 / Working directory / UTF-8 / VM options /
   invalid source release 等常见问题），并**改回本版本口径**：密码三环境自适应、
   主菜单 0 退出（不是「只能 Ctrl+C」）、补 macOS/Linux 章节。

吸收后指标（时为 src 6386 行；第三轮对齐后为 **6534 行 / 49 文件，总 146 用例**，见第 16 节）。
当时的分类明细中 DbIntegrationTest 41 已在第三轮回退为 40，总数 147 → 146。

**未采纳项（明确记录，避免以后又被合回来）**：V2.0 的 `Main` 主循环（无退出路径）、
`ConsoleUtil.readPassword`（无条件弹框）、去掉注册即时密码校验、以及其 db/wal/shm。
（原列的 DbUtil/schema/nickname 三项已在第三轮按用户要求照抄 V2.0，不再是「未采纳」，见第 16 节。）

## 15. 测试套件默认排除 UI 弹窗测试（重要，别再改回去）

`PasswordDialogTest` 会**真的创建 6 个置顶模态 Swing 窗口并抢焦点**（第一个用例循环 6 个 prompt）。
把它放进默认套件会导致「跑一次测试被打断 6 次」，在演示/写代码时极其干扰。

现行约定：
- 该类打 `@Tag("ui")`；`build.sh test` 与 `build.ps1 test` 都带 `--exclude-tag ui`
- 默认套件 **144 个用例**（12 个类中的 11 个），全绿、**零弹窗**
- 显式 `./build.sh test-ui` / `.\build.ps1 test-ui` 才跑那 2 个 UI 用例，合计 146
- 两个脚本跑测试时都加 `-Dmindflow.ui.quiet=true`：`PasswordDialog` 据此关闭
  `setAlwaysOnTop` / `setAutoRequestFocus` / `toFront` / `requestFocus`，不再抢焦点；
  测试中的「置顶」与「自动聚焦」两条断言在 quiet 模式下相应跳过（非 quiet 下仍严格校验）
- 文档口径：**总用例 146，默认执行 144，UI 2 个按需执行**。不要写成「146 个默认全跑」

程序本身在 IDEA 里运行时弹密码框是**预期行为**（无系统控制台，避免明文回显），
在系统终端里运行则走星号掩码、不弹任何窗口。

## 16. 【最新权威口径】DbUtil / BaseDao / schema 已照抄 V2.0（2026-12-10 第三轮）

用户明确要求「抄」。**第 2、3、9 节中关于 DbUtil 瘦身、schema v4、8 张表、DELETE 日志的表述全部作废**，
以本节为准。第 14 节「未采纳项」里关于 DbUtil / schema 的两条也作废。

### 现在的事实（与 V2.0 完全一致）

| 项 | 当前值 |
|---|---|
| `src/util/DbUtil.java` | **521 行**，与 V2.0 逐字一致 |
| `src/dao/BaseDao.java` | **242 行**，与 V2.0 逐字一致 |
| `src/resources/schema.sql` | **149 行 / 9 张表**，与 V2.0 逐字一致 |
| schema 版本 | **v3**（`BASELINE_VERSION=1` + 2 个迁移） |
| 表数量 | **9 张**：users / subjects / knowledge_points / questions / answer_records / wrong_questions / daily_plans / study_sessions / **review_reminders** |
| 并发设施 | **保留**：全局公平 `ReentrantLock dbLock`、`ThreadLocal<Connection> txConnection`、`ThreadLocal<Integer> txDepth`、`getDbLock()`；BaseDao 五处 lock/unlock |
| 单例 | **双重检查锁**（volatile instance + synchronized 块） |
| 日志模式 | **WAL**（`journal_mode=WAL`、`synchronous=NORMAL`、`busy_timeout=5000`、`foreign_keys=ON`） |
| 死 API | `close()` / `isManaged()` / `inTransaction()` / `executeUpdate()` **保留**（V2.0 原样） |
| `splitStatements` | V2.0 的 49 行引号/注释感知版本 |

迁移表（**只有两级**）：

| 版本 | 变更 |
|---|---|
| v1 | schema.sql 基线建表（9 张表） |
| v2 | 清理 review_reminders 历史重复待复习记录；建 `uk_review_pending` 部分唯一索引（`WHERE is_reviewed=0`）；建 `idx_answer_records_user_time` 复合索引 |
| v3 | `users` 增加 `exam_year` 列（CHECK 1000–9999） |

**`review_reminders` 表仍然存在**（Java 侧提醒功能已删除，表作为遗留结构保留）。
文档口径：该表与 `knowledge_points` 一样属「保留但未开放完整菜单功能」，**不要说它已被删除或已被 v4 迁移清理**。
`uk_review_pending` 索引**存在**。

### 测试口径

- 默认 `./build.sh test`：**144 个用例全绿**（与 V2.0 的 144 一致）
- 集成测试恢复 V2.0 原样：**8 线程 × 5 次并发 UPSERT**（锁已恢复，该测试重新成立）、
  **shutdown 释放 dbLock 回归**（断言 holdCount 归零、tryLock 成功）
- 我此前新增的「死表清理校验」「40 次重复写入原子性」「shutdown 幂等无残留」**已移除**（与 V2.0 对齐）
- `MainNavigationTest` 6 个用例保留（按本版本「0 能退出」语义），`PasswordDialogTest` 2 个标 ui 默认排除
- 分类明细：DbIntegrationTest 40、FillBlankGradingTest 21、PasswordUtilTest 17、FileExportUtilTest 12、
  JsonUtilTest 11、TimestampUtilTest 10、TrueFalseGradingTest 10、ChoiceGradingTest 7、
  MainNavigationTest 6、QuestionTest 6、GradingStrategyFactoryTest 4、PasswordDialogTest 2 = **146 总计**，
  默认执行 **144**（排除 2 个 UI）

### 仍然保留的 bug 修复（这些文件与 V2.0 不同，是故意的）

只剩 6 个 java 文件有差异：`Main.java`、`ConsoleUtil.java`、`PasswordDialog.java`、
`QuestionService.java`（仅注释）、`MainNavigationTest.java`、`PasswordDialogTest.java`。
对应四件事：
1. 密码输入三环境自适应（终端星号 / IDEA 弹框 / 无头明确报错），**不采纳无条件弹框**
2. 主菜单与认证菜单 `[0]` **干净退出**，finally 调幂等 shutdown()，**不采纳「只能 Ctrl+C」**
3. 顶层菜单标签「退出」且无默认值，子菜单标签「返回」，**不采纳「返回主菜单」误标**
4. 注册时输完密码即时校验强度

**副作用说明（可以写进文档当作优点）**：因为保留了干净退出路径，WAL 在正常退出时会被 checkpoint，
`-wal`/`-shm` 侧车文件随之删除——实测正常跑完并退出后目录里只剩 `mindflow.db`。
所以「WAL 会留侧车导致换机漏拷」的风险在本版本被退出路径兜住了；但**仍要强调先正常退出再拷目录**。

### 代码规模

src **6534 行 / 49 文件**（以实际 wc -l 为准），test 12 个类。
61 个 java 文件中 **55 个与 V2.0 逐字一致**。

## 17. 组员最终版 zip（MindFlowV2.0(1)(2).zip）核对结论（2026-12-14）

对 12-10 17:51 微信收到的 `MindFlowV2.0(1)(2).zip`（与 `(1).zip` MD5 相同，为同一份）做了全量核对：
解压副本编译 + 全部 144 测试通过；与上一包 `MindFlow新版本.zip`（12-10 11:23）逐文件 diff。

### 该 zip 相对上一包的新改动（共 11 个源文件 + 3 个测试 + 启动说明）

1. **菜单导航语义**：认证/主菜单 `[0]` 从「退出」改为「返回」，主循环无正常退出路径（只能 EOF/Stop）；
   子菜单 0 项标签统一「返回主菜单」（实际只回上一级，标签与行为不符）；
   错题详情选 0 直接 return；`addQuestionInteractive` 返回 boolean，取消添加跳过收尾暂停。
2. **昵称移除**：User 删 nickname 属性、构造器两参；UserDao INSERT 用 username 回填 nickname 列
   （兼容旧库 NOT NULL），UPDATE 不再写该列；UserService 删昵称校验；界面统一显示用户名。schema 未改。
3. **填空判分增强**：全角 `；／` 分隔符、空白归一化（含全角空格、Locale.ROOT）、
   `(should) start` 自动展开两种可接受写法（中文括号也认）、答案展示标注「任选一个」。
4. **密码输入一刀切弹窗**：readPassword 删除终端星号分支，所有环境弹 Swing 框；
   PasswordDialog 加置顶/居中/双事件抢焦点；MaskedPassword 成死代码；headless 下注册登录全瘫。
5. **测试 133 → 144**：新增 MainNavigationTest 4 用例（子进程驱动，Fixture 预注册绕开弹窗）、
   PasswordDialogTest 2 用例；FillBlankGradingTest 补 5 用例；DbIntegrationTest 同步去昵称。
6. **启动说明 17 → 87 行**：换机迁移、IDEA/JDK 21 配置、依赖检查、UTF-8、常见报错。
7. 删除 gen_course_docs.py / generate_doc.py 两个文档生成脚本；答辩材料、build 脚本、lib 未变。

### 与本仓库 main 的关系（重要）

排除 CRLF 行尾差异后，该 zip 与 main（c89b297）**只差 4 个源文件 + 2 个测试**，
且方向是 main 在 zip 之后又演进（本地 12-10 18:58 vs zip 10:46）：

| 分歧点 | zip 最终版 | 本仓库 main |
|---|---|---|
| 顶层菜单 0 | 返回，进程只能 Stop | 退出程序，finally 幂等 shutdown |
| 子菜单 0 标签 | 「返回主菜单」（误标） | 「返回」（与实际一致） |
| 密码输入 | 一律弹窗 | 终端星号 + IDE 弹窗 + headless 报错三档 |
| 注册密码校验 | 填完考研信息才报错 | 输完密码即时校验 |
| 导航/UI 测试断言 | 按 zip 语义 | 按 main 语义重写，UI 测试 @Tag("ui") + quiet 开关 |

**结论：zip 的全部功能增量 main 均已吸收**（六项见第 14 节，数据层照抄见第 16 节），
无需再从 zip 合并任何代码；zip 的四处退步（无退出路径、一刀切弹窗、误标标签、晚校验）维持不采纳。

### zip 打包卫生问题（留档，转告组员）

- `.git` 带着 78 个未提交改动打包，HEAD 停在 346a7ba；`.idea/misc.xml` 仍指 jbr-17 + JDK_17_PREVIEW
- `mindflow.db-shm/-wal` 热拷贝残留（WAL 168KB 未 checkpoint），单拷 db 会丢最近数据
- `out/` 编译产物、空 `src/thread/` 目录、死代码 MaskedPassword.java 一并入包
- 答辩材料 md 第 41/42/283 行仍写「昵称」，与其代码已不一致
- 协作方式应改为 GitHub 分支 + PR，不再微信传整包快照

## 18. 文档生成器移出仓库（2026-12-14）

课程文档的 Python 生成器与配套 json 已从仓库移除，本地归档于 `~/Code/Java/MindFlow-doctools-archive-20261214/`（300KB）。

移出清单（9 + 1）：

| 文件 | 作用 | 移出原因 |
|---|---|---|
| `generate_doc.py` | 生成设计文档 docx | 依赖不在仓库的模板 docx 与 toc_pagemap |
| `gen_course_docs.py` | 四份课程文档公共库 + 生成 | 文档已定稿 |
| `gen_personal_reports.py` | 5 份个人实验报告 | 同上 |
| `gen_defense_materials.py` | 答辩材料 md | 依赖 `/tmp/mfdemo` 录屏日志，他人机器无法复跑 |
| `gen_defense_ppt.py` | 答辩 PPT | 文档已定稿 |
| `gen_worklog.py` | 某日工作日志 docx | 一次性产物 |
| `scan_docx_residuals.py` | 扫描 docx 过期口径 | 文档定稿后无用 |
| `draw_structure.py` | Pillow 画结构图 | 图已产出 |
| `toc_pagemap.json` | 目录→页码映射 | 仅服务于 generate_doc.py |
| `提交版/gen_submission.py` | 提交版打包入口 | 依赖上述全部模块，一并移出 |

**运行影响：无。** build.sh / build.ps1 / start.cmd / src / test 对这些文件零引用，已实测 144 用例全绿。
`提交版/` 与 `documents/` 的 docx/pptx 成品仍保留在本地磁盘，只是继续被 .gitignore 排除、不入库。

需要重新生成文档时：从归档目录拷回、装好 `python-docx` / `python-pptx` / `Pillow`、
把占位符（成员A~E、2026XXXX000N、指导教师）改回真实信息即可；`generate_doc.py` 的模板路径
已改为 `MINDFLOW_TEMPLATE` 环境变量。

## 19. 启动说明并入 README，根目录 txt 移除（2026-12-14）

《启动系统先看他.txt》（125 行）与 README 重叠约 60%，已把**独有且有价值**的部分并入 README，
txt 本身移出仓库（归档在 `~/Code/Java/MindFlow-doctools-archive-20261214/`）。

重叠加删掉的部分（README 已有）：快速开始命令、密码三种环境对照表、判分规则速查、换机拷库要点。

并入 README 的部分（原 txt 独有）：

1. **IDEA 配置全流程扩充为 8 步**——`.idea/` 与 `*.iml` 被 .gitignore 排除，clone 下来是裸项目，
   必须手配 SDK/模块依赖/源码根/运行配置，README 原来只有 5 行显然不够：
   打开层级 → Project SDK 21 → Module SDK → Sources/Test Root → lib 四 jar → 运行配置
   （Working directory 必须是项目根）→ UTF-8 VM options → 启动成功判据。
2. **菜单返回与退出对照表**——顺手修掉 README 第 21 行的事实错误：
   原文写「所有菜单统一支持 `[0]` 返回上一级」，与代码不符（认证/主菜单 `0` 是退出程序，
   见 `Main.java` 的 `selectFromMenu("退出", ...)`）。现改为两类语义对照表。
3. **排障 5 条**并入「常见问题」：invalid source release / 依赖缺失 / 找不到 schema.sql /
   换机看不到账号 / 改完代码跑旧效果。
4. **换机 WAL 侧车文件说明**——正常退出会 checkpoint 并合并，强杀后拷目录会丢记录。

同步修正：技术栈里 python-docx/pptx 标注为「生成器已移出仓库」；README 项目结构树去掉该 txt；
文档索引去掉「Windows 启动指引」一行。

**对运行零影响**：已验证 144 用例全绿；README 成为唯一入口文档。

## 20. 答辩材料移出仓库（2026-12-14）

`答辩材料/` 目录（1.1MB：答辩讲稿 md 41KB + 答辩 PPT 1.1MB）已整体移出仓库，
归档在 `~/Code/Java/MindFlow-doctools-archive-20261214/答辩材料/`，本地磁盘原位置也已删除。

理由：属课程交付成品（与 `documents/`、`提交版/` 同类），非程序运行所需，
且讲稿里有全组姓名分工、本机路径等个人信息载体。

同步改动：
- README 项目结构树去掉该目录；文档索引删掉「答辩讲稿与问答准备」一行，
  并加一句说明：以下 docx/pptx 不入仓库（`.gitignore` 排除 `documents/`），口径以本文件为准
- 「运行与测试只依赖 src/test/lib + 构建脚本」那句改为：`documents/` 与答辩材料均为本地交付产物

**注意：`documents/` 与 `提交版/` 的 docx/pptx 成品仍在本地磁盘上**（继续被 .gitignore 排除），
交作业与答辩演示不受影响；只是不再有任何一份文档进入公开仓库。
