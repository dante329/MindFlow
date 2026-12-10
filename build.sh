#!/bin/bash
# ============================================================
# MindFlow 考研备考复习系统 - 构建 & 测试脚本
# 用法:
#   ./build.sh          # 编译源码 + 运行测试
#   ./build.sh compile  # 仅编译源码
#   ./build.sh test     # 编译并运行单元测试
#   ./build.sh run      # 编译并启动程序
#   ./build.sh clean    # 清理编译产物
# ============================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$PROJECT_DIR/src"
TEST_DIR="$PROJECT_DIR/test"
LIB_DIR="$PROJECT_DIR/lib"
OUT_DIR="$PROJECT_DIR/out"
OUT_CLASSES="$OUT_DIR/classes"
OUT_TEST="$OUT_DIR/test"

JAVA_VERSION="21"

# 与 build.ps1 保持一致：强制 UTF-8，避免中文菜单/题干在 Windows 控制台乱码
JAVA_ENCODING_ARGS=(-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8)

info()  { printf '[INFO] %s\n' "$1"; }
warn()  { printf '[WARN] %s\n' "$1"; }
error() { printf '[ERROR] %s\n' "$1" >&2; exit 1; }

# ---------- 检查 Java 版本 ----------
check_java() {
    if ! command -v javac &> /dev/null; then
        error "未找到 javac，请安装 JDK $JAVA_VERSION+"
    fi
    local version
    version=$(javac -version 2>&1 | grep -oE '[0-9]+' | head -1)
    if [ "$version" -lt "$JAVA_VERSION" ]; then
        error "需要 JDK $JAVA_VERSION+，当前版本: $(javac -version 2>&1)"
    fi
    info "Java 版本检查通过: $(javac -version 2>&1)"
}

# ---------- 编译源码 ----------
compile() {
    info "编译源码..."
    # 清理陈旧的 class，避免旧产物（如 IDEA 曾输出到 out/ 根目录或 out/test）
    # 在 classpath 中遮蔽新编译的类，导致 NoSuchMethodError 之类的诡异错误
    rm -rf "$OUT_CLASSES" "$OUT_TEST"
    rm -rf "$OUT_DIR"/util "$OUT_DIR"/dao "$OUT_DIR"/model "$OUT_DIR"/service \
           "$OUT_DIR"/strategy "$OUT_DIR"/thread "$OUT_DIR"/exception "$OUT_DIR"/factory \
           "$OUT_DIR"/Main.class
    mkdir -p "$OUT_CLASSES"
    
    # 复制资源文件
    if [ -d "$SRC_DIR/resources" ]; then
        cp -r "$SRC_DIR/resources" "$OUT_CLASSES/"
    fi
    
    javac -encoding UTF-8 -d "$OUT_CLASSES" \
        -cp "$LIB_DIR/*" \
        --release "$JAVA_VERSION" \
        $(find "$SRC_DIR" -name '*.java')
    
    info "编译完成 → $OUT_CLASSES"
}

# ---------- 编译并运行测试 ----------
test() {
    compile
    
    if [ ! -d "$TEST_DIR" ] || [ -z "$(find "$TEST_DIR" -name '*.java' 2>/dev/null)" ]; then
        warn "未找到测试文件，跳过测试"
        return
    fi
    
    local junit_jar="$LIB_DIR/junit-platform-console-standalone-1.10.3.jar"
    if [ ! -f "$junit_jar" ]; then
        error "未找到 JUnit jar: $junit_jar"
    fi
    
    info "编译测试..."
    mkdir -p "$OUT_TEST"

    # JUnit 的 --class-path 由 JUnit 自己解析，不会像 JVM 启动器那样展开 lib/* 通配符，
    # 因此这里显式把每个 jar 拼进 classpath（排除 junit 自身，避免重复加载）
    local lib_cp=""
    local jar
    for jar in "$LIB_DIR"/*.jar; do
        [ -e "$jar" ] || continue
        case "$(basename "$jar")" in
            junit-platform-console-standalone*) continue ;;
        esac
        lib_cp="$lib_cp:$jar"
    done

    javac -encoding UTF-8 -d "$OUT_TEST" \
        -cp "$OUT_CLASSES:$LIB_DIR/*" \
        --release "$JAVA_VERSION" \
        $(find "$TEST_DIR" -name '*.java')
    
    info "运行单元测试..."
    java "${JAVA_ENCODING_ARGS[@]}" -jar "$junit_jar" \
        execute \
        --class-path "$OUT_TEST:$OUT_CLASSES$lib_cp" \
        --scan-class-path "$OUT_TEST" \
        --details summary
}

# ---------- 运行程序 ----------
run() {
    compile
    info "启动 MindFlow..."
    java "${JAVA_ENCODING_ARGS[@]}" -cp "$OUT_CLASSES:$LIB_DIR/*" Main
}

# ---------- 清理 ----------
clean() {
    info "清理编译产物..."
    rm -rf "$OUT_DIR/classes" "$OUT_DIR/test"
    info "清理完成"
}

# ---------- 主入口 ----------
check_java

case "${1:-all}" in
    compile)  compile ;;
    test)     test ;;
    run)      run ;;
    clean)    clean ;;
    all)      test ;;
    *)
        echo "用法: $0 {compile|test|run|clean}"
        exit 1
        ;;
esac
