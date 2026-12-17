"""离线时用固定 AIMessage 演示调度，--cloud 时才让模型选工具。"""
import argparse

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition


@tool
def demo_score(homework: float, lab: float, exam: float) -> str:
    """计算课件虚构样例分数。作业、实验、考试均为 0 到 100 分。"""
    if not all(0 <= score <= 100 for score in (homework, lab, exam)):
        return "分数超出范围，请检查输入。"
    return f"{homework * 0.3 + lab * 0.3 + exam * 0.4:.1f}"


@tool
def notice(topic: str) -> str:
    """查询模拟通知，支持主题：实验报告。"""
    return "练习报告请交到模拟平台。" if topic == "实验报告" else "暂无相关通知。"


TOOLS = [demo_score, notice]
EXAMPLE = "请调用 demo_score 算出作业80、实验90、考试100的示例总分。"


def simulate(messages):
    last = messages[-1]
    if isinstance(last, ToolMessage):
        return AIMessage(content="课件示例分数：" + last.content)
    return AIMessage(content="", tool_calls=[{
        "name": "demo_score", "args": {"homework": 80, "lab": 90, "exam": 100}, "id": "t1"
    }])


def build(respond=simulate):
    def agent(state):
        messages = state["messages"]
        if sum(isinstance(m, ToolMessage) for m in messages) >= 3:
            return {"messages": [AIMessage(content="已达到工具调用上限，请检查参数。")]}
        return {"messages": [respond(messages)]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cloud", action="store_true")
    parser.add_argument("--ask", default=EXAMPLE)
    args = parser.parse_args()
    if not args.cloud and args.ask != EXAMPLE:
        parser.error("离线仅演示固定算分样例，自由提问请配合 --cloud。")
    try:
        respond = simulate
        if args.cloud:
            from cloud import chat_model
            respond = chat_model().bind_tools(TOOLS).invoke
        result = build(respond).invoke({"messages": [HumanMessage(content=args.ask)]},
                                       {"recursion_limit": 10})
        for msg in result["messages"]:
            print(msg.type, getattr(msg, "tool_calls", None) or msg.content)
        if not any(isinstance(m, ToolMessage) for m in result["messages"]):
            print("本轮没有工具执行记录。")
    except Exception as exc:
        if not args.cloud:
            raise
        from cloud import fail
        fail(exc)
