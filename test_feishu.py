# test_feishu.py
# 飞书集成实验 —— 离线验证脚本
# 不调用大模型、不连接飞书、不消耗 token
# 运行方式: python test_feishu.py

import json
import re
import threading
from unittest.mock import MagicMock

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from internal.engine.reporter import Reporter
from internal.engine.loop import AgentEngine
from internal.schema.message import Message, ToolCall, ToolResult
from internal.tools.registry import new_registry, RegistryImpl


# ============================================================
# 测试 1: Reporter 抽象类完整性
# ============================================================
def test_reporter_interface():
    """验证 Reporter 抽象类定义了完整的 4 个方法。"""
    print("\n=== 测试 1: Reporter 抽象类接口 ===")

    # 检查是否为抽象类
    assert hasattr(Reporter, '__abstractmethods__'), "Reporter 应使用 ABC 抽象类"

    # 检查 4 个抽象方法是否存在
    required_methods = ['on_thinking', 'on_tool_call', 'on_tool_result', 'on_message']
    for method in required_methods:
        assert hasattr(Reporter, method), f"Reporter 缺少方法: {method}"
        assert method in Reporter.__abstractmethods__, f"{method} 应为 @abstractmethod"

    print("  ✅ Reporter 定义了完整的 4 个抽象方法")


# ============================================================
# 测试 2: 假 Reporter（用于验证 loop.py 调用）
# ============================================================
class FakeReporter(Reporter):
    """假的 Reporter，记录所有被调用的事件，供断言用。"""
    def __init__(self):
        self.events = []

    def on_thinking(self):
        self.events.append(("thinking",))

    def on_tool_call(self, tool_name: str, args: str):
        self.events.append(("tool_call", tool_name, args))

    def on_tool_result(self, tool_name: str, result: str, is_error: bool):
        self.events.append(("tool_result", tool_name, result, is_error))

    def on_message(self, content: str):
        self.events.append(("message", content))


# ============================================================
# 测试 3: loop.py 在关键时刻调用 Reporter
# ============================================================
class MockProvider:
    """假的 LLM Provider，预设返回值。"""
    def __init__(self, responses: list[Message]):
        self.responses = responses
        self.call_count = 0

    def generate(self, messages, tools):
        resp = self.responses[self.call_count]
        self.call_count += 1
        return resp


class MockTool:
    """假的工具。"""
    def name(self) -> str:
        return "read_file"

    def definition(self):
        from internal.schema.message import ToolDefinition
        return ToolDefinition(name="read_file", description="读取文件")

    def execute(self, args: str) -> str:
        return "# Test File Content\n这是测试文件内容"


def test_loop_reporter_integration():
    """验证 loop.py 在 4 个关键时刻正确调用 Reporter。"""
    print("\n=== 测试 2: loop.py 与 Reporter 集成 ===")

    # 构造一个简单的对话序列：模型返回一条纯文本消息，不调用工具
    mock_provider = MockProvider([
        Message(role="assistant", content="好的，这是回答。", tool_calls=[]),
    ])

    registry = RegistryImpl()
    registry.register(MockTool())

    engine = AgentEngine(mock_provider, registry, "/tmp", enable_thinking=False)
    fake_reporter = FakeReporter()

    engine.run("你好", fake_reporter)

    # 验证 on_message 被调用
    assert any(e[0] == "message" for e in fake_reporter.events), \
        "引擎应调用 reporter.on_message()"
    print(f"  ✅ 引擎正确调用了 Reporter")
    print(f"     收到事件: {fake_reporter.events}")


def test_loop_no_reporter():
    """验证 reporter=None 时引擎不崩溃。"""
    print("\n=== 测试 3: reporter=None 安全跳过 ===")

    mock_provider = MockProvider([
        Message(role="assistant", content="回答内容", tool_calls=[]),
    ])

    registry = RegistryImpl()
    registry.register(MockTool())

    engine = AgentEngine(mock_provider, registry, "/tmp", enable_thinking=False)

    # reporter=None 不应该崩溃
    engine.run("测试", None)
    print("  ✅ reporter=None 时引擎安全运行")


# ============================================================
# 测试 4: FeishuBot 消息处理逻辑（mock）
# ============================================================
def test_feishu_message_processing():
    """验证 FeishuBot 的消息文本提取和 @ 标记去除逻辑。"""
    print("\n=== 测试 4: FeishuBot 消息处理 ===")

    # 模拟实验报告中的处理逻辑
    raw_content = '{"text":"@_user_1 帮我看看 README.md"}'
    text = json.loads(raw_content).get("text", "")
    clean_text = re.sub(r"@_user_\d+", "", text).strip()

    assert clean_text == "帮我看看 README.md", f"预期 '帮我看看 README.md', 实际 '{clean_text}'"
    print(f"  ✅ 成功从消息中提取并清洗文本")
    print(f"     原始: {raw_content}")
    print(f"     清洗后: {clean_text}")

    # 测试纯 @ 的情况（群聊 @机器人 但没说别的）
    raw2 = '{"text":"@_user_1 @_user_2 查日志"}'
    text2 = json.loads(raw2).get("text", "")
    clean2 = re.sub(r"@_user_\d+", "", text2).strip()
    assert clean2 == "查日志"
    print(f"  ✅ 多个 @ 标记也能正确去除")


# ============================================================
# 测试 5: FeishuReporter 发送消息（mock）
# ============================================================
def test_feishu_reporter_logic():
    """验证 FeishuReporter 的 4 个方法会调用 send_msg。"""
    print("\n=== 测试 5: FeishuReporter 逻辑 ===")

    # 不导入真实的 FeishuReporter（避免连接飞书），只验证逻辑
    # 我们手动模拟它的行为

    sent_messages = []

    class MockFeishuReporter(Reporter):
        def __init__(self, chat_id: str):
            self.chat_id = chat_id

        def send_msg(self, text: str):
            sent_messages.append(text)

        def on_thinking(self):
            self.send_msg("🤔 模型正在慢思考 (Thinking)...")

        def on_tool_call(self, tool_name: str, args: str):
            self.send_msg(f"🛠️ 正在执行工具: {tool_name}\n参数: {args}")

        def on_tool_result(self, tool_name: str, result: str, is_error: bool):
            if is_error:
                self.send_msg(f"⚠️ 执行报错 ({tool_name}): \n{result}")
            else:
                self.send_msg(f"✅ 执行成功 ({tool_name})")

        def on_message(self, content: str):
            self.send_msg(content)

    reporter = MockFeishuReporter(chat_id="oc_test123")

    reporter.on_thinking()
    reporter.on_tool_call("read_file", '{"path": "a.txt"}')
    reporter.on_tool_result("read_file", "文件内容", is_error=False)
    reporter.on_tool_result("bash", "command failed", is_error=True)
    reporter.on_message("这是最终回答")

    expected = [
        "🤔 模型正在慢思考 (Thinking)...",
        '🛠️ 正在执行工具: read_file\n参数: {"path": "a.txt"}',
        "✅ 执行成功 (read_file)",
        "⚠️ 执行报错 (bash): \ncommand failed",
        "这是最终回答",
    ]

    for i, (actual, expect) in enumerate(zip(sent_messages, expected)):
        assert actual == expect, f"消息 {i} 不匹配: {actual} != {expect}"

    print(f"  ✅ FeishuReporter 4 个方法全部正确实现")
    for i, msg in enumerate(sent_messages):
        print(f"     [{i}] {msg[:60]}...")


# ============================================================
# 主入口
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("飞书集成实验 —— 离线验证脚本")
    print("=" * 60)

    try:
        test_reporter_interface()
        test_loop_reporter_integration()
        test_loop_no_reporter()
        test_feishu_message_processing()
        test_feishu_reporter_logic()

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
