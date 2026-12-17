"""第 9 章练习。每个 thread_id 对应一件独立的审核事项。"""
import argparse
from operator import add
from pathlib import Path
from typing import Annotated, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

# 全部为模拟材料，不代表学校通知。可替换成题目给出的资料。
RULES = {
    "补考": "补考申请由任课教师核对情况后回复。",
    "成绩": "成绩异议需交给任课教师复核。",
    "作业": "本次练习的作业交到模拟课程平台，提交后检查回执。",
    "调课": "本次练习的调课信息以模拟平台公告为准。",
}
UNKNOWN = "现有材料不足，请补充问题或咨询教师。"


class State(TypedDict, total=False):
    question: str
    topic: str
    needs_review: bool
    docs: list[str]
    draft: str
    decision: dict
    answer: str
    logs: Annotated[list[str], add]


def classify(s):
    q = s["question"]
    topic = next((t for t in RULES if t in q), "其他")
    review = any(w in q for w in ("补考", "成绩", "申诉", "复核", "争议", "改分"))
    return {"topic": topic, "needs_review": review, "logs": ["分类/" + topic]}


def retrieve(s):
    docs = [v for k, v in RULES.items() if k in s["question"]]
    return {"docs": docs, "logs": [f"命中{len(docs)}条"]}


def review(s):
    decision = interrupt({"question": s["question"], "docs": s["docs"], "draft": s["draft"]})
    return {"decision": decision, "logs": ["人工复核"]}


def finish(s):
    answer = s["draft"]
    if s["needs_review"]:
        decision = s.get("decision") or {}
        if decision.get("approved") is True:
            answer = decision.get("edited_answer", "").strip() or answer
        else:
            answer = "草稿未获通过，请联系教师。"
    return {"answer": answer, "logs": ["定稿"]}


def build(checkpointer=None, generator=None):
    def compose(s):
        docs = "\n".join(s["docs"])
        answer = UNKNOWN
        if docs:
            answer = generator(s["question"], docs) if generator else docs
        return {"draft": answer, "logs": ["起草"]}

    graph = StateGraph(State)
    for name, fn in [("classify", classify), ("retrieve", retrieve), ("compose", compose),
                     ("review", review), ("finish", finish)]:
        graph.add_node(name, fn)
    graph.add_edge(START, "classify")
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "compose")
    graph.add_conditional_edges("compose", lambda s: s["needs_review"],
                                {True: "review", False: "finish"})
    graph.add_edge("review", "finish")
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer or InMemorySaver())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?")
    parser.add_argument("--thread", help="指定新事项 ID，或恢复待审事项的原 ID")
    parser.add_argument("--cloud", action="store_true", help="联网调用 TokenHub 起草")
    parser.add_argument("--resume", choices=["approve", "edit", "reject"])
    parser.add_argument("--text", default="")
    args = parser.parse_args()
    if args.resume:
        if not args.thread or args.question or args.cloud:
            parser.error("恢复时请给出 --thread，不要再传问题或 --cloud。")
        if args.resume == "edit" and not args.text.strip():
            parser.error("修改答复需提供 --text。")
    elif not (args.question or "").strip():
        parser.error("请输入问题。")
    generator = None
    if args.cloud:
        from cloud import draft
        generator = draft
    tid = args.thread or uuid4().hex[:10]
    cfg = {"configurable": {"thread_id": tid}}
    print("练习数据 | thread_id =", tid)
    with SqliteSaver.from_conn_string(str(Path(__file__).with_name("practice.sqlite"))) as cp:
        app = build(cp, generator)
        snapshot = app.get_state(cfg)
        if args.resume:
            if "review" not in snapshot.next:
                raise SystemExit("没有待审事项，请检查 thread_id 或是否已完成。")
            data = Command(resume={"approved": args.resume != "reject",
                                   "edited_answer": args.text if args.resume == "edit" else ""})
        else:
            if snapshot.values:
                raise SystemExit("该 ID 已使用，请换新 ID，或用 --resume 恢复。")
            data = {"question": args.question}
        result = app.invoke(data, cfg)
        print(" → ".join(result["logs"]))
        if result.get("__interrupt__"):
            print("待复核（模拟教师视图）", result["__interrupt__"][0].value)
            print(f"恢复示例：python assistant_graph.py --thread {tid} --resume approve")
        else:
            print("答复：", result["answer"])


if __name__ == "__main__":
    main()
