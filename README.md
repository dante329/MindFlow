# MindFlow 考研复习系统

> G01 课程设计项目 — 基于 **纯 Java SE 21 + 原生 JDBC + SQLite** 的命令行考研复习管理系统
>
> **跨平台：macOS / Linux / Windows 均可运行。** 同一份代码、同一个数据库文件，整目录拷贝即可换机。

---

## 功能概览

| 模块 | 说明 |
|------|------|
| 用户管理 | 注册、登录、个人资料（目标院校/专业/考试年份与日期），PBKDF2 加盐慢哈希存储 |
| 科目管理 | 预设考研四科（政治/英语/数学/专业课），支持自定义，Service 层校验归属防越权 |
| 题库管理 | 选择题 / 判断题 / 填空题，按科目和关键词检索（LIKE 通配符已转义） |
| 答题练习 | 随机刷题、只做未做题、按题型刷、错题重做，实时计时并落库学习时长；填空题支持全角分隔符与 `(should)` 可选词 |
| 错题本 | 自动收集错题，原子 UPSERT 累计错次，掌握度分级（0–3 级），标记已掌握后重做跳过 |
| 每日计划 | 设定每日目标题数与考试日期（主菜单倒计时），跟踪完成进度，查看最近 7 天 |
| 学习统计 | 各科正确率、最近 20 条答题记录回看、CSV 导出（防公式注入） |

**菜单返回与退出**（两类语义不同，别混淆）：

| 位置 | 输入 `0` | 说明 |
|---|---|---|
| 认证菜单（注册/登录）、主菜单 | **退出程序** | 走 `finally` 调 `DbUtil.shutdown()`，WAL checkpoint 后干净结束，无需 Ctrl+C |
| 所有子菜单（选科目、刷题方式、题库、错题本、账号管理等） | **返回上一级** | 进程继续运行 |

有默认值的输入项（刷题方式、题数）直接回车取默认值；没有默认值的菜单直接回车会提示「请输入数字。」并继续等待，不会崩溃退出。

首次使用自动导入 **121 道示例题**（政治/英语/数学/专业课；课程演示用，非官方真题库）。

### 判分规则速查

| 题型 | 输入 | 容错 |
|---|---|---|
| 选择题 | `A`/`B`/`C`/`D` | 大小写不敏感 |
| 判断题 | `T`/`F` | 也接受 `对`/`错`/`正确`/`错误` |
| 填空题（单空） | 直接填答案 | 大小写不敏感、多余空白（含全角空格）忽略 |
| 填空题（多空） | `答案1;答案2` | 分隔符支持半角 `;` 与全角 `；`；**每空都要填**，只对一空不算整题正确 |
| 填空题等价答案 | 任填其一 | 标准答案 `rains / should rain` 用 `/` 或全角 `／` 分隔，命中任意一个即该空正确 |
| 填空题可选词 | `start` 或 `should start` | 标准答案写作 `(should) start`，半角 `()` 与全角 `（）` 都支持 |

> 数学表达式里的括号（如 `f(x):x>0`）不会被当成可选词处理，有专门测试守护。


---

## 环境要求

- **JDK 21+**（使用 switch 表达式、record、增强 instanceof、文本块等语法）
- 无需 Maven / Gradle，依赖 jar 已随仓库提供在 `lib/`，clone 下来直接能跑
- SQLite 由 `sqlite-jdbc` 内嵌驱动提供，**不需要单独安装数据库**

### 技术约束（课程设计要求）

本项目**只使用 Java SE 21 标准库 + 原生 JDBC**，不引入任何框架：

| 常见做法 | 本项目的实现 |
|---------|-------------|
| Spring / Spring Boot | 手写单例 + 分层调用 |
| MyBatis / Hibernate | 原生 JDBC + `PreparedStatement` |
| HikariCP 等连接池 | 进程内共享单连接（单用户 CLI，无并发写入） |
| Gson / Jackson | 手写 `JsonUtil` 轻量解析器 |
| jBCrypt / Spring Security Crypto | JDK `SecretKeyFactory` 实现 PBKDF2 |
| SLF4J / Logback | 手写 `LogUtil`（纯 JDK，支持级别与 `{}` 占位符） |
| Maven / Gradle | `build.sh`（Mac/Linux）+ `build.ps1`（Windows）+ `lib/*.jar` classpath |

> `lib/` 中的 SLF4J jar 为历史遗留，**当前代码不依赖**，日志由 `util/LogUtil` 输出。

---

## 快速开始

### macOS / Linux

```bash
cd MindFlow
./build.sh run        # 编译并启动
./build.sh test       # 编译并跑测试（默认动作，排除 UI 弹窗测试）
./build.sh test-ui    # 只跑密码弹框 UI 测试（会弹窗）
./build.sh compile    # 只编译
./build.sh clean      # 清理 out/classes 与 out/test（不动数据库和导出文件）
```

提示权限不足时执行 `chmod +x build.sh`。

### Windows

**方式一（最简单）：双击 `start.cmd`。**

方式二（PowerShell）：

```powershell
cd MindFlow
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 run
```

`build.ps1` 支持与 `build.sh` 相同的动作：`all`（默认，编译+测试）、`compile`、`test`、`run`、`clean`。

JDK 未配到 `JAVA_HOME` / `PATH` 时可显式指定：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 run -JdkHome "C:\path\to\jdk-21"
```

> Windows 端逐步指引（含换机、IDEA 配置、排障）见下方 [IntelliJ IDEA](#intellij-idea) 一节。

### IntelliJ IDEA

> `.idea/` 与 `*.iml` 不进仓库，所以 **clone 下来是"裸项目"**，首次打开必须按下面配一遍 SDK 与依赖。

1. **打开**：Welcome 页 → Open（或 File → Open），选**整个 MindFlow 文件夹**（能同时看到 `src` 和 `lib` 的那一层），不要只打开 `Main.java` 或 `src`。这是普通 Java 项目，不需要建 Maven / Spring Boot 工程。
2. **项目 SDK**：File → Project Structure（`Ctrl+Alt+Shift+S`，macOS `Cmd+;`）→ Project →
   Project SDK 选 **JDK 21**（没有就 Add SDK → JDK 选安装目录，或 Download JDK 下载 21；必须选 JDK 根目录，里面要有 `bin/java` 与 `bin/javac`，只有 JRE 不够）；
   Language level 选 21，别开 Preview。
3. **模块 SDK**：同窗口 → Modules → MindFlow → Dependencies → Module SDK 设为 Project SDK（21）。
4. **源码根**：右键 `src` → Mark Directory as → Sources Root；右键 `test` → Mark Directory as → Test Sources Root。
5. **依赖**：Modules → Dependencies，确认已有一个能解析到 `lib/` 四个 jar 的库（`sqlite-jdbc-3.46.1.0`、`slf4j-api-2.0.16`、`slf4j-nop-2.0.16`、`junit-platform-console-standalone-1.10.3`）。
   缺失就点 `+` → JARs or Directories → 选中这四个 jar，Scope 选 Compile，Apply。
6. **运行配置**：打开 `src/Main.java`，点 `main` 左侧绿三角运行一次生成配置，然后 Run → Edit Configurations 检查：
   Main class `Main`（无包名）、Use classpath of module `MindFlow`、JRE 为 JDK 21、**Working directory 为项目根目录**（能同时看到 `src`、`lib`、`mindflow.db`；这里不对会报找不到 `src/resources/schema.sql`）。
7. **编码与 VM options**（Program arguments 留空）：
   ```
   -Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8
   ```
   没有该输入框时用 Modify options → Add VM options 打开。中文乱码时再把 Settings → Editor → File Encodings 的 Global/Project Encoding 都设为 UTF-8。
8. 看到「MindFlow 考研复习」+ 注册/登录菜单即启动成功。首次运行若卡在等待输入，先点红色 Stop 再配好重跑。

数据库路径可用系统属性覆盖（测试与多环境隔离）：

```bash
java -Dmindflow.db.path=/tmp/demo.db -cp "out/classes:lib/*" Main
```

---

## 密码输入（三种环境自动适配）

程序自行判断运行环境并选择对应的安全输入方式，**无需手动配置**：

| 运行环境 | 输入方式 | 实现 |
|---|---|---|
| 系统终端（Terminal / iTerm / Linux tty / PowerShell） | 逐字显示 `*`，支持退格 | `MaskedPassword`：Windows 走 PowerShell `ReadKey`，Unix 走 `stty -echo -icanon` + `/dev/tty` |
| IDEA 等无系统控制台的运行窗口 | 弹出独立密码框，避免明文回显 | `PasswordDialog`（Swing `JPasswordField`） |
| 既无控制台又无图形界面（纯 SSH 无 X11、CI） | 明确报错并提示改用系统终端 | `GraphicsEnvironment.isHeadless()` 判定 |

密码规则：长度 **6–128** 个字符。注册时输完密码立即校验强度，不合格当场提示。

---

## 项目结构

```
MindFlow/
├── src/
│   ├── Main.java           # 主入口 & 菜单路由（更多操作收纳进子菜单）
│   ├── model/              # 实体类（Question 继承体系 + User/WrongQuestion/DailyPlan...）
│   ├── dao/                # 数据访问层（BaseDao 模板 + 各实体 DAO）
│   ├── service/            # 业务逻辑层（User/Quiz/WrongBook/Plan/Statistics/Subject...）
│   ├── strategy/           # 策略模式 - 判分逻辑
│   ├── factory/            # 工厂模式 - 题目创建
│   ├── exception/          # Business / DataAccess / Duplicate / DataNotFound / EndOfInput
│   ├── util/
│   │   ├── DbUtil          # 共享连接、事务、SAVEPOINT 嵌套、schema 迁移
│   │   ├── PasswordUtil    # PBKDF2 哈希 + 旧格式兼容 + 透明升级
│   │   ├── MaskedPassword  # 终端星号掩码输入（Win/Unix 双实现）
│   │   ├── PasswordDialog  # 无控制台环境的 Swing 密码框
│   │   ├── JsonUtil        # 手写 JSON 解析
│   │   ├── TimestampUtil   # 健壮时间解析
│   │   ├── LogUtil         # 纯 JDK 日志
│   │   ├── FileExportUtil  # CSV 导出（公式注入防护）
│   │   └── ConsoleUtil     # 控制台输入输出、菜单选择、EOF 处理
│   └── resources/schema.sql
├── test/                   # JUnit 5 单元 + 集成测试（临时库）
├── lib/                    # 依赖 jar
├── out/                    # 编译输出（gitignore）
├── exports/                # CSV 导出目录（gitignore）
├── documents/              # 课程文档（设计/开发/测试/答辩/个人报告）
├── build.sh                # Mac / Linux 构建脚本
├── build.ps1               # Windows 构建脚本
├── start.cmd               # Windows 一键启动
├── .gitattributes          # 行尾统一规则
└── DOC_FACTS.md            # 文档口径事实清单（内部备忘）
```

> 运行与测试只依赖 `src/`、`test/`、`lib/` 和两个构建脚本。`documents/`（课程文档成品）与答辩材料
> 均为本地交付产物，不入仓库。
> 课程文档的 Python 生成器（`generate_doc.py` / `gen_*.py` / `draw_structure.py` / `toc_pagemap.json`）
> 已移出仓库单独归档——它们只用于生成 docx/pptx，与程序运行无关，且依赖本机模板与录屏日志，无法在他人机器直接复跑。

### 设计模式

- **单例模式** — DbUtil、各 Service、各 Dao
- **工厂模式** — `QuestionFactory` 根据题型创建题目对象
- **策略模式** — `GradingStrategy` 接口 + 选择/判断/填空三种判分实现，`GradingStrategyFactory` 分发
- **模板方法** — `Question.formatDisplay()` 定义显示骨架、子类重写细节；`BaseDao` 封装 JDBC 通用流程，子类只提供 SQL 与行映射

---

## 数据库

SQLite 本地存储，**9 张表**：`users` / `subjects` / `knowledge_points` / `questions` / `answer_records` / `wrong_questions` / `daily_plans` / `study_sessions` / `review_reminders`。

**并发与事务**：进程内共享单个 SQLite 连接，所有数据库访问统一走一把**全局可重入公平锁**（`DbUtil.dbLock`）串行化，保证 SQLite 单写者语义；事务通过 `ThreadLocal` 绑定连接（`txConnection` / `txDepth`），嵌套调用用 SAVEPOINT 隔离，内层失败只回滚到保存点。

**运行参数**：`foreign_keys=ON`（级联删除生效）、`journal_mode=WAL`（写前日志，读写并发更好、崩溃可恢复）、`synchronous=NORMAL`（WAL 下的推荐折中）、`busy_timeout=5000`（避免立即报 `SQLITE_BUSY`）。

> WAL 会产生 `-wal`/`-shm` 侧车文件。本项目主菜单 `[0]` 是**干净退出**，退出时 `finally` 调 `DbUtil.shutdown()` 关闭连接，WAL 随之 checkpoint、侧车文件被删除——实测正常退出后目录里只剩 `mindflow.db`。**换机或打包前务必先正常退出程序**，不要强杀进程。

**版本迁移**：通过 `PRAGMA user_version` 管理，当前 **v3**。

| 版本 | 变更内容 |
|------|---------|
| v1 | `schema.sql` 基线建表（9 张表） |
| v2 | 清理 `review_reminders` 历史重复待复习记录；建 `uk_review_pending` 部分唯一索引（`WHERE is_reviewed = 0`，同一用户同一题最多一条待复习）；建 `idx_answer_records_user_time` 复合索引 |
| v3 | `users` 增加 `exam_year` 列（带 1000–9999 CHECK 约束），注册时可填写并持久化考试年份 |

迁移脚本集中在 `DbUtil.MIGRATIONS`，每步在独立事务中执行并写入新版本号；幂等、可增量升级，老库首次启动自动补齐，**已有账号与学习记录不会丢失**。

> `knowledge_points` 表与 `SubjectService` 中的知识点方法保留，但当前菜单未开放完整入口，不作为已交付功能介绍。
>
> `review_reminders` 表同样保留在 schema 中（连同 `uk_review_pending` 索引），但**定时提醒的 Java 代码已整体下线**
> （`ReviewService` / `ReviewReminderThread` / `ReviewReminderDao` / `ReviewReminder` 与 `src/thread` 包均已删除），
> 复习改由错题本驱动。该表属遗留结构，不作为已交付功能介绍。
>
> 同样地，`DailyPlanDao.countStreak()`（真实连续打卡天数，含断档中断与「今天未打卡不清零」逻辑）已在 DAO 层实现并有 4 项测试覆盖，但当前菜单未展示。
>
> 考试日期由用户在「每日计划 → 设置考试日期」手动填写（输入 0 清除）；注册时填写的 `exam_year` 仅做持久化，**当前版本没有「按年份自动推算初试日期」的逻辑**。

---

## 安全设计

| 风险 | 防护措施 |
|------|---------|
| 密码明文/弱哈希 | PBKDF2WithHmacSHA256，210,000 次迭代，16 字节随机盐，格式 `pbkdf2-sha256$迭代数$盐$哈希` |
| 旧账号无法登录 | 兼容历史 SHA-256 格式，登录成功后**透明升级**为 PBKDF2 |
| 哈希比较时序攻击 | `MessageDigest.isEqual` 常量时间比较 |
| SQL 注入 | 全部查询使用 `PreparedStatement` 占位符 |
| LIKE 通配符注入 | 关键词中的 `%` `_` `\` 统一转义并配合 `ESCAPE '\'` |
| 越权访问（IDOR） | Service 层校验 `user_id` 归属，跨用户访问返回业务异常 |
| 错题本重复行 | SQLite 原生 `ON CONFLICT ... DO UPDATE` 原子 UPSERT |
| CSV 公式注入 | 以 `= + - @ \t \r` 开头的单元格加 `'` 前缀中和 |
| 导出路径穿越 | 文件名前缀白名单净化（仅允许中英文、数字、`_`、`-`） |
| 密码回显 | 三环境自适应掩码输入（见上文），任何情况下都不明文回显 |
| 异常信息泄漏 | `DataAccessException` 对用户隐藏 SQL 细节，完整堆栈写日志 |

> 本课程作业为**本地单机、无网络暴露面**场景，未实现登录失败锁定与用户名枚举耗时均衡；这两项属于联网服务的防护范畴，不在本次演示范围内。

---

## 运行测试

```bash
./build.sh test          # macOS / Linux
.\build.ps1 test         # Windows
```

当前共 **146 个测试用例**（12 个测试类）。默认 `./build.sh test` 跑 **144 个**，
另外 2 个密码弹框用例标了 `@Tag("ui")` **默认排除**——它们会真的弹出置顶模态窗口并抢焦点，
跑一次普通测试就被打断 6 次。需要验证弹框行为时显式执行：

```bash
./build.sh test-ui      # macOS / Linux
.\build.ps1 test-ui     # Windows
```

两个构建脚本跑测试时都会带 `-Dmindflow.ui.quiet=true`，即使显式跑 UI 测试也不置顶抢焦点。
覆盖范围：

- **策略模式判分** — 选择/判断/填空，含填空答案中的逗号、冒号、转义引号；
  等价答案 `/`／`／`、`(should)`／`（should）` 可选词、全角分号 `；`、空白归一化（含全角空格），
  并有专门用例守护数学表达式括号（如 `f(x):x>0`）不被误当作可选词
- **工厂模式** — 题型到实体的映射
- **密码工具** — PBKDF2 格式、旧 SHA-256 兼容、透明升级判定、密码长度策略
- **JSON / 时间戳解析** — 边界与畸形输入容错
- **文件导出** — 公式注入中和、路径穿越净化、BOM 与 CSV 转义
- **数据访问层集成测试**（临时 SQLite 库）— schema 版本与外键、事务提交/回滚/SAVEPOINT 嵌套、错题原子 UPSERT、连续打卡断档、批量查询消除 N+1、LIKE 转义、`shutdown()` 释放 dbLock 回归、**8 线程 × 5 次并发 UPSERT 原子性**
- **CLI 导航回归**（`MainNavigationTest`，真子进程驱动）— 认证/主菜单 `[0]` 干净退出（退出码 0）、子菜单 `[0]` 返回上一级且进程存活、空输入重提示不崩溃、账号统一用用户名展示（不再维护独立昵称）、管道输入耗尽优雅退出
- **密码弹框行为**（`PasswordDialogTest`，`@Tag("ui")` 默认排除，用 `test-ui` 显式跑）— 自动获得焦点、置顶且模态、掩码字符为 `*`、关闭窗口只取消本次输入不结束进程（无图形界面时自动跳过；`quiet` 模式下不校验置顶与焦点）

> 集成测试使用 `@TempDir` 独立库文件，不会污染 `mindflow.db`。

---

## 数据与换机

- 数据库文件 `mindflow.db` 在项目根目录，**已被 `.gitignore` 排除**，不进仓库。
- 换电脑：**先正常退出程序**，再复制整个项目目录（含 `mindflow.db`）即可保留账号与学习记录。
  本项目用 WAL 日志模式，运行中会出现 `mindflow.db-wal` / `-shm` 侧车文件；主菜单 `[0]` 正常退出会触发 checkpoint 并把它们合并回 `mindflow.db`。**不要强杀进程后直接拷**，否则会丢最近的答题记录。
- **打包发给别人时不要带 `mindflow.db`**，让对方首次运行自行建库，避免混入你的账号和学习记录。
- 想重置全部数据：退出程序后删除 `mindflow.db`，下次启动自动建库并导入示例题。

---

## 本版精简说明（课堂演示版）

为让课堂讲解与现场演示更聚焦，本版在**保留全部核心功能**的前提下做了减法。
代码口径尽量与组员 V2.0 包保持一致（**61 个 Java 文件中 55 个逐字相同**），
只在四处确认是 bug 的地方保留修复：密码输入三环境自适应、主菜单 `[0]` 干净退出、
顶层菜单标签与默认值、注册即时密码校验。src 由 7707 行精简到 **6534 行 / 49 文件**。

| 移除项 | 原因 |
|---|---|
| 定时复习提醒子系统的 Java 代码（后台线程 + Service + DAO + Model） | 单用户 CLI 不需要常驻调度线程；复习改由**错题本**驱动，语义更直观。`review_reminders` 表作为遗留结构保留在 schema 中 |
| 登录失败锁定 `LoginAttemptGuard`（已移除） | 课程作业、本地单机场景，不作为演示重点 |

同时新增/改进：

- Windows 构建链（`build.ps1` / `start.cmd`）与启动指引
- 三环境自适应密码掩码输入（`MaskedPassword` / `PasswordDialog`）
- `Main.java` 菜单重构（473 → 307 行），`ConsoleUtil` 瘦身（345 → 125 行）
- 账号统一用用户名，不再维护独立昵称（`nickname` 列保留兼容旧库并统一写用户名）
- 填空题判分增强：全角 `；／（）`、`(should)` 可选词、空白归一化，数学括号不误伤
- CLI 导航回归测试与密码弹框行为测试（后者标 `ui` 默认排除）
- 注册时密码强度即时校验
- `.gitattributes` 统一行尾：仓库内一律 LF，`.cmd`/`.bat`/`.ps1` 保持 CRLF，二进制不转换
- `build.sh` 与 `build.ps1` 均强制 UTF-8，中文输出跨平台一致

### 组员最终版 zip 核对结论（2026-12-14）

对微信收到的 `MindFlowV2.0(1)(2).zip`（12-10 17:51，与 `(1).zip` 为同一份）做了全量核对：
其相对上一包的全部功能增量——**填空判分增强（全角分隔符 / `(should)` 可选词 / 空白归一化）、
去昵称统一用户名、错题详情 0 返回、添加题目可取消、密码框抢焦点改进、CLI 导航与密码框测试、
启动说明扩充**——本分支均已吸收并验证（总计 146 用例，默认 144 + UI 2 全绿）。

四处与 zip 有意不同（确认为 zip 侧退步，不采纳）：

| 分歧点 | zip 最终版 | 本分支 |
|---|---|---|
| 顶层菜单 `[0]` | 返回，进程只能 Stop/EOF 结束 | **退出程序**，finally 幂等 shutdown，WAL 正常收尾 |
| 子菜单 0 项标签 | 「返回主菜单」（实际只回上一级，误标） | 「返回」，与行为一致 |
| 密码输入 | 一律弹 Swing 框，headless 环境不可用 | 终端星号 / IDE 弹窗 / headless 明确报错三档自适应 |
| 注册密码校验 | 填完考研信息才报错 | 输完密码即时校验强度 |

明细与逐项证据见 [`DOC_FACTS.md`](DOC_FACTS.md) 第 14、16、17 节。

> **精简前的完整版本（含全部原始文档）已另行归档保留，未删除任何文档。**
>
> - 代码：git 标签 `v1.1-complete`（commit `346a7ba`，src 7707 行 / 53 文件，136 测试全绿），已推送远端，可随时 checkout 复现。
> - 代码 + 全部文档的物理归档：维护者本地另行保存（40MB，36 份 docx/pptx，含 `documents/`、`提交版/`、原始数据库）。已验证该备份可独立编译、136 测试全绿。

---

## 文档索引

> 以下 docx/pptx 是课程交付成品，**不入仓库**（`.gitignore` 排除 `documents/`），仅列出处方便本地查对。
> 文档口径以 [`DOC_FACTS.md`](DOC_FACTS.md) 为准。

| 文档 | 位置 |
|---|---|
| 系统设计文档 | `documents/G01-MindFlow考研复习系统设计文档.docx` |
| 系统开发文档 | `documents/G01-MindFlow考研复习系统开发文档.docx` |
| 实验设计报告 | `documents/G01-MindFlow考研复习系统实验设计报告.docx` |
| 测试用例说明 | `documents/G01-MindFlow考研复习系统测试用例说明.docx` |
| 测试总报告 | `documents/G01-MindFlow考研复习系统测试总报告.docx` |
| 答辩 PPT | `documents/G01-MindFlow考研复习系统答辩PPT.pptx` |
| 个人实验报告（5 份） | `documents/2026*.docx` |

---

## 常见问题

**Q：提示「SQLite JDBC 驱动未找到」**
A：`lib/` 缺失或不完整，从仓库恢复其中四个 jar。

**Q：中文乱码**
A：两个构建脚本都已强制 UTF-8。若在 IDEA 里直接运行，请按上文加 VM options，并把 IDE 控制台编码设为 UTF-8。

**Q：Windows 上 `start.cmd` 一闪而过**
A：脚本末尾有 `pause`，正常会停住显示错误。若仍闪退，改用 PowerShell 手动执行 `build.ps1 run` 看完整报错，通常是 JDK 低于 21 或 `JAVA_HOME` 指错。

**Q：Mac 上能不能跑 Windows 那套脚本？**
A：不需要。Mac/Linux 用 `build.sh`，Windows 用 `build.ps1`/`start.cmd`，两者产物与行为一致，数据库文件互通。

**Q：报 `invalid source release: 21` / `UnsupportedClassVersionError` / 找不到 `jbr-17`**
A：IDEA 里三处 JDK 要同时统一为 21：Project SDK、Module SDK、Run Configuration 的 JRE。另可在 Compiler → Java Compiler 把 Target bytecode version 设为 21。

**Q：报 `org.sqlite.JDBC` / `org.slf4j` / `org.junit.jupiter` 不存在**
A：`lib/` 四个 jar 不全，或 IDEA 模块依赖没挂上。按上方「IntelliJ IDEA」第 5 步重新添加。

**Q：报找不到 `src/resources/schema.sql`**
A：Run Configuration 的 Working directory 不是项目根目录。改成项目根目录（或 `$PROJECT_DIR$`）。

**Q：换了电脑看不到原来的账号**
A：确认 `mindflow.db` 已随目录一起拷到运行配置指向的项目根目录；旧库首次打开会自动升级 schema（当前 v3），账号与记录不丢。

**Q：改完代码跑起来还是旧效果**
A：先停掉旧进程（IDEA 红色 Stop 或 `Ctrl+F2`），再 Build → Rebuild Project，然后重跑。

---

## 技术栈

- Java SE 21（标准库）
- SQLite（sqlite-jdbc 3.46.1，原生 JDBC）
- JUnit 5（junit-platform-console-standalone 1.10.3）
- python-docx / python-pptx（课程文档生成器用，已移出仓库单独归档，不参与程序运行）
