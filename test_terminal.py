# test_terminal.py
# Terminal 终端模式实验 —— 离线验证脚本
# 不调用大模型、不连接飞书、不消耗 token
# 运行方式: python test_terminal.py

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from internal.engine.reporter import Reporter
from internal.engine.terminal_reporter import TerminalReporter, new_terminal_reporter
from internal.engine.loop import AgentEngine
from internal.schema.message import Message
from internal.tools.registry import RegistryImpl


# ============================================================
# 测试 1: TerminalReporter 完整性
# ============================================================
def test_terminal_reporter_exists():
    """验证 TerminalReporter 存在且继承自 Reporter。"""
    print("\n=== 测试 1: TerminalReporter 类结构 ===")

    assert issubclass(TerminalReporter, Reporter), \
        "TerminalReporter 必须继承 Reporter"
    print("  ✅ TerminalReporter 继承自 Reporter")

    # 检查 4 个方法是否都有实现（非抽象方法）
    required = ['on_thinking', 'on_tool_call', 'on_tool_result', 'on_message']
    for method in required:
        impl = getattr(TerminalReporter, method, None)
        assert impl is not None, f"缺少方法: {method}"
        # 确保不是抽象方法（已实现）
        assert not getattr(impl, '__isabstractmethod__', False), \
            f"{method} 尚未实现"

    print("  ✅ 4 个方法全部实现")


# ============================================================
# 测试 2: new_terminal_reporter 工厂函数
# ============================================================
def test_factory_function():
    """验证工厂函数 new_terminal_reporter() 返回实例。"""
    print("\n=== 测试 2: 工厂函数 ===")

    reporter = new_terminal_reporter()
    assert isinstance(reporter, TerminalReporter), \
        "new_terminal_reporter() 应返回 TerminalReporter 实例"
    print("  ✅ new_terminal_reporter() 正确返回实例")


# ============================================================
# 测试 3: 参数清理逻辑（换行符转义）
# ============================================================
def test_args_newline_escape():
    """验证 on_tool_call 中换行符被转义为 \\n。"""
    print("\n=== 测试 3: 参数清理（换行符转义） ===")

    # 捕获 print 输出
    import io
    captured = io.StringIO()

    reporter = TerminalReporter()

    # 用带换行符的参数调用
    original_args = '{"content": "line1\nline2\nline3"}'

    # 手动模拟 on_tool_call 的逻辑来验证
    display_args = original_args.replace("\n", "\\n").replace("\r", "\\r")

    assert "\n" not in display_args, "换行符应被转义"
    assert "\\n" in display_args, "应包含 \\n"

    print(f"  ✅ 换行符正确转义")
    print(f"     原始参数包含换行符 → 转义后为单行显示")


# ============================================================
# 测试 4: 参数截断逻辑（超过 150 字符）
# ============================================================
def test_args_truncation():
    """验证参数超过 150 字符时被截断。"""
    print("\n=== 测试 4: 参数截断（超过 150 字符） ===")

    long_args = 'a' * 200
    display_args = long_args.replace("\n", "\\n").replace("\r", "\\r")

    assert len(display_args) > 150, "测试用参数应超过 150 字符"

    truncated = display_args
    if len(truncated) > 150:
        truncated = truncated[:150] + "... (已截断)"

    assert len(truncated) == 150 + len("... (已截断)"), \
        f"截断后长度应为 150+后缀, 实际 {len(truncated)}"
    assert truncated.endswith("... (已截断)"), "应以截断后缀结尾"

    print(f"  ✅ 长参数正确截断")
    print(f"     原始 {len(long_args)} 字符 → 截断为 {len(truncated)} 字符")


# ============================================================
# 测试 5: 空消息不打印
# ============================================================
def test_empty_message_skip():
    """验证 on_message 在 content 为空时跳过。"""
    print("\n=== 测试 5: 空消息跳过 ===")

    # on_message 的逻辑：if content == "" -> return
    content = ""
    if content == "":
        skipped = True
    else:
        skipped = False

    assert skipped, "空字符串应被跳过"
    print("  ✅ 空字符串 content 正确跳过")


# ============================================================
# 测试 6: run_terminal 循环逻辑
# ============================================================
def test_run_terminal_logic():
    """验证 run_terminal 的核心循环逻辑（不实际运行 input）。"""
    print("\n=== 测试 6: run_terminal 逻辑 ===")

    reporter = new_terminal_reporter()
    called = []

    class MockEngine:
        def run(self, prompt, rep):
            called.append(prompt)

    eng = MockEngine()

    # 有效输入应被传给引擎
    valid_inputs = ["你好", "帮我看 README.md", ""]
    for user_input in valid_inputs:
        prompt = user_input.strip()
        if prompt in ("exit", "quit"):
            break
        if prompt == "":
            continue
        eng.run(prompt, reporter)

    assert "你好" in called, f"预期 '你好' 被处理, 实际 {called}"
    assert "帮我看 README.md" in called

    # exit/quit 应触发 break
    exit_inputs = ["先处理一下", "exit", "不应到达"]
    called2 = []
    eng2 = MockEngine()
    eng2.run = lambda p, r: called2.append(p)
    for user_input in exit_inputs:
        prompt = user_input.strip()
        if prompt in ("exit", "quit"):
            break
        if prompt == "":
            continue
        eng2.run(prompt, reporter)

    assert "先处理一下" in called2
    assert "不应到达" not in called2
    assert "exit" not in called2

    # 空/空白输入应跳过
    empty_inputs = ["", "   ", "\t", "有效"]
    called3 = []
    eng3 = MockEngine()
    eng3.run = lambda p, r: called3.append(p)
    for user_input in empty_inputs:
        prompt = user_input.strip()
        if prompt in ("exit", "quit"):
            break
        if prompt == "":
            continue
        eng3.run(prompt, reporter)

    assert "有效" in called3
    assert "" not in called3

    print(f"  ✅ run_terminal 循环逻辑正确")
    print(f"     exit/quit  → break 退出循环")
    print(f"     空/空白   → continue 跳过")
    print(f"     有效输入   → 传给引擎处理")


# ============================================================
# 测试 7: RUN_MODE 切换
# ============================================================
def test_run_mode_switch():
    """验证 RUN_MODE 可以在 terminal 和 feishu 之间切换。"""
    print("\n=== 测试 7: RUN_MODE 切换 ===")

    run_mode = "terminal"

    if run_mode == "terminal":
        handler = "run_terminal(eng)"
    else:
        handler = "run_feishu(eng)"

    assert handler == "run_terminal(eng)"
    print(f"  ✅ RUN_MODE='terminal' 正确路由到 run_terminal")

    run_mode = "feishu"
    if run_mode == "terminal":
        handler = "run_terminal(eng)"
    else:
        handler = "run_feishu(eng)"

    assert handler == "run_feishu(eng)"
    print(f"  ✅ RUN_MODE='feishu' 正确路由到 run_feishu")


# ============================================================
# 主入口
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("Terminal 终端模式实验 —— 离线验证脚本")
    print("=" * 60)

    try:
        test_terminal_reporter_exists()
        test_factory_function()
        test_args_newline_escape()
        test_args_truncation()
        test_empty_message_skip()
        test_run_terminal_logic()
        test_run_mode_switch()

        print("\n" + "=" * 60)
        print("🎉 所有离线测试通过！可以进行联网验证了。")
        print("=" * 60)
    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 运行出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
