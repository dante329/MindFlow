# MindFlow 考研备考复习系统

> G01 课程设计项目 — 基于 **纯 Java SE 21 + 原生 JDBC + SQLite** 的命令行考研复习管理系统

## 功能概览

| 模块 | 说明 |
|------|------|
| 用户管理 | 注册、登录、个人资料（目标院校/专业/考试日期），PBKDF2 密码存储 + 登录失败限流 |
| 科目管理 | 预设考研四科（政治/英语/数学/专业课），支持自定义，越权访问防护 |
| 题库管理 | 选择题 / 判断题 / 填空题，按科目和关键词检索（LIKE 通配符已转义） |
| 答题练习 | 随机刷题、按题型刷、错题重做、**艾宾浩斯复习模式**，实时计时并落库学习时长 |
| 错题本 | 自动收集错题，原子 UPSERT 累计错次，掌握度分级（0–3 级） |
| 每日计划 | 设定每日目标题数，跟踪完成进度，**真实连续打卡天数** |
| 学习统计 | 各科正确率、答题趋势、待复习统计，CSV 导出（防公式注入） |
| 复习提醒 | 艾宾浩斯遗忘曲线**七阶段完整闭环**，后台线程提醒 + 阶段推进 |

## 环境要求

- **JDK 21+**（使用 switch 表达式、record、增强 instanceof 等语法）
- 无需额外构建工具，依赖 jar 已包含在 `lib/` 目录

### 技术约束（课程设计要求）

本项目**只使用 Java SE 21 标准库 + 原生 JDBC**，不引入任何框架：

| 常见做法 | 本项目的实现 |
|---------|-------------|
| Spring / Spring Boot | 手写单例 + 分层调用 |
| MyBatis / Hibernate | 原生 JDBC + `PreparedStatement` |
| HikariCP 等连接池 | 进程内共享连接 + `ReentrantLock` 串行化 |
| Gson / Jackson | 手写 `JsonUtil` 轻量解析器 |
| jBCrypt / Spring Security Crypto | JDK `SecretKeyFactory` 实现 PBKDF2 |
| SLF4J / Logback | 手写 `LogUtil`（纯 JDK，支持级别与 `{}` 占位符） |
| Maven / Gradle | `build.sh` 脚本 + `lib/*.jar` classpath |

> `lib/` 中的 SLF4J jar 为历史遗留，**当前代码不依赖**，日志由 `util/LogUtil` 输出。

## 快速开始

```bash
# 编译 + 运行测试
./build.sh

# 仅编译
./build.sh compile

# 运行程序
./build.sh run

# 清理编译产物
./build.sh clean
```

或在 IntelliJ IDEA 中直接运行 `src/Main.java`。

数据库路径可通过系统属性覆盖（测试与多环境隔离用）：

```bash
java -Dmindflow.db.path=/tmp/demo.db -cp "out/classes:lib/*" Main
```

## 项目结构

```
MindFlow/
├── src/                    # 源码
│   ├── Main.java           # 主入口 & 控制台菜单
│   ├── model/              # 实体类（Question 继承体系）
│   ├── dao/                # 数据访问层（BaseDao 模板 + 各实体 DAO）
│   ├── service/            # 业务逻辑层（User/Quiz/Review/Plan/Statistics...）
│   ├── strategy/           # 策略模式 - 判分逻辑
│   ├── factory/            # 工厂模式 - 题目创建
│   ├── thread/             # 复习提醒后台线程（daemon + 定时调度）
│   ├── exception/          # 自定义异常（Business/DataAccess/Duplicate/AccountLocked/EndOfInput）
│   ├── util/               # 工具类
│   │   ├── DbUtil          # 共享连接、事务、savepoint 嵌套、schema 迁移
│   │   ├── PasswordUtil    # PBKDF2 哈希 + 旧格式兼容 + 透明升级
│   │   ├── LoginAttemptGuard # 登录失败限流（指数退避）
│   │   ├── JsonUtil        # 手写 JSON 解析
│   │   ├── TimestampUtil   # 健壮时间解析
│   │   ├── LogUtil         # 纯 JDK 日志
│   │   ├── FileExportUtil  # CSV 导出（公式注入防护）
│   │   └── ConsoleUtil     # 控制台输入输出（密码无回显、EOF 处理）
│   └── resources/          # schema.sql
├── test/                   # 单元测试与集成测试（JUnit 5）
├── lib/                    # 依赖 jar（sqlite-jdbc, junit-platform-console-standalone）
├── out/                    # 编译输出
├── exports/                # CSV 导出目录
├── build.sh                # 构建 & 测试脚本
├── generate_doc.py         # 设计文档生成器
└── gen_course_docs.py      # 课程配套文档生成器
```

## 设计模式

- **单例模式** — DbUtil、各 Service、各 Dao（双重检查锁）
- **工厂模式** — QuestionFactory 根据题型创建题目对象
- **策略模式** — GradingStrategy 接口 + 三种判分实现
- **模板方法** — `Question.formatDisplay()` 定义显示骨架，子类重写细节；`BaseDao` 封装 JDBC 通用流程，子类只提供 SQL 与行映射

## 数据库

SQLite 本地存储，9 张表：users / subjects / knowledge_points / questions / answer_records / wrong_questions / daily_plans / study_sessions / review_reminders

首次运行时自动建表并导入示例数据（121 道题）。

**运行参数**：`journal_mode=WAL`（读写并发）、`busy_timeout=5000`（避免 `SQLITE_BUSY`）、`foreign_keys=ON`（级联删除生效）。

**版本迁移**：通过 `PRAGMA user_version` 管理 schema 版本，当前为 **v2**。

| 版本 | 变更内容 |
|------|---------|
| v1 | `schema.sql` 基线建表 |
| v2 | 新增 `uk_review_pending` 部分唯一索引（同一用户同一题最多一条待复习提醒）、`idx_answer_records_user_time` 复合索引；清理历史重复提醒 |

迁移脚本集中在 `DbUtil.MIGRATIONS`，每步在独立事务中执行并写入新版本号，可重复执行、可增量升级，老库 `mindflow.db` 首次启动时自动补齐。

## 安全设计

| 风险 | 防护措施 |
|------|---------|
| 密码明文/弱哈希 | PBKDF2WithHmacSHA256，210000 次迭代，16 字节随机盐，格式 `pbkdf2-sha256$迭代数$盐$哈希` |
| 旧账号无法登录 | 兼容历史 SHA-256 格式，登录成功后**透明升级**为 PBKDF2 |
| 哈希比较时序攻击 | `MessageDigest.isEqual` 常量时间比较 |
| 暴力破解 | `LoginAttemptGuard` 按用户名限流：5 次失败锁定，指数退避（30s → 60s → … 上限 900s） |
| 用户名枚举 | 登录失败统一提示「用户名或密码错误」，并对不存在的用户执行一次假哈希校验以均衡耗时 |
| SQL 注入 | 全部查询使用 `PreparedStatement` 占位符 |
| LIKE 通配符注入 | 关键词中的 `%` `_` `\` 统一转义并配合 `ESCAPE '\'` |
| 越权访问（IDOR） | Service 层校验 `user_id` 归属，跨用户访问返回业务异常 |
| 错题本 TOCTOU | SQLite 原生 `ON CONFLICT ... DO UPDATE` 原子 UPSERT，并发下不产生重复行 |
| CSV 公式注入 | 以 `= + - @ \t \r` 开头的单元格加 `'` 前缀中和 |
| 导出路径穿越 | 文件名前缀白名单净化（仅允许中英文、数字、`_`、`-`） |
| 密码回显 | `System.console().readPassword()` 无回显输入，无 Console 时降级并提示 |
| 异常信息泄漏 | `DataAccessException` 对用户隐藏 SQL 细节，完整堆栈写日志 |
| 密码强度 | 注册时校验：长度 8–64，必须同时含字母与数字 |

## 运行测试

```bash
./build.sh test
```

当前共 **136 个测试用例**，全部通过，覆盖：

- **策略模式判分** — 选择/判断/填空，含填空答案中的逗号、冒号、转义引号、`/` 等价答案
- **工厂模式** — 题型到实体的映射
- **密码工具** — PBKDF2 格式、旧 SHA-256 兼容、透明升级判定、密码强度策略
- **JSON / 时间戳解析** — 边界与畸形输入容错
- **登录限流** — 触发阈值、指数退避、大小写不敏感、账号隔离
- **文件导出** — 公式注入中和、路径穿越净化、BOM 与 CSV 转义
- **数据访问层集成测试**（临时 SQLite 库）— schema 版本与外键、事务提交/回滚/savepoint 嵌套、错题并发 UPSERT（8 线程 × 5 次）、艾宾浩斯七阶段推进与答错重置、连续打卡断档、批量查询消除 N+1、LIKE 转义、`shutdown()` 锁释放

> 集成测试使用 `@TempDir` 独立库文件，不会污染 `mindflow.db`。

## 技术栈

- Java SE 21（标准库）
- SQLite（sqlite-jdbc 3.46.1，原生 JDBC）
- JUnit 5（junit-platform-console-standalone 1.10.3）
- python-docx（仅用于生成课程设计文档，不参与程序运行）
