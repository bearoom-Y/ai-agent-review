import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

import assistant_graph as ag
import tool_loop as tl


def config(tid):
    return {"configurable": {"thread_id": tid}}


class Practice(unittest.TestCase):
    def test_plain(self):
        s = ag.build().invoke({"question": "作业交到哪里？"}, config("a"))
        self.assertNotIn("__interrupt__", s)
        self.assertIn("回执", s["answer"])
        self.assertEqual(len(s["logs"]), 4)

    def test_unknown(self):
        generate = Mock()
        s = ag.build(generator=generate).invoke({"question": "食堂开门吗"}, config("b"))
        self.assertEqual(s["answer"], ag.UNKNOWN)
        generate.assert_not_called()

    def test_generated_draft(self):
        generate = Mock(return_value="依据模拟公告")
        s = ag.build(generator=generate).invoke({"question": "调课"}, config("c"))
        generate.assert_called_once_with("调课", ag.RULES["调课"])
        self.assertEqual(s["answer"], "依据模拟公告")

    def test_reject_and_isolate(self):
        graph = ag.build()
        s = graph.invoke({"question": "作业成绩有争议"}, config("d"))
        self.assertTrue(s["__interrupt__"])
        self.assertNotIn("answer", s)
        self.assertFalse(graph.get_state(config("e")).values)
        end = graph.invoke(Command(resume={"approved": False}), config("d"))
        self.assertIn("未获通过", end["answer"])

    def test_restart(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "demo.sqlite")
            with SqliteSaver.from_conn_string(path) as cp:
                ag.build(cp).invoke({"question": "补考"}, config("f"))
            with SqliteSaver.from_conn_string(path) as cp:
                graph = ag.build(cp)
                self.assertIn("review", graph.get_state(config("f")).next)
                end = graph.invoke(Command(resume={"approved": True, "edited_answer": "改后"}),
                                   config("f"))
                self.assertEqual(end["answer"], "改后")
                self.assertEqual(end["logs"].count("人工复核"), 1)

    def test_tool_loop(self):
        result = tl.build().invoke({"messages": [HumanMessage(content=tl.EXAMPLE)]})
        msgs = result["messages"]
        self.assertEqual([m.type for m in msgs], ["human", "ai", "tool", "ai"])
        self.assertEqual(msgs[2].tool_call_id, msgs[1].tool_calls[0]["id"])
        self.assertIn("91.0", msgs[-1].content)

    def test_no_tools(self):
        graph = tl.build(lambda messages: AIMessage(content="你好"))
        self.assertEqual(len(graph.invoke({"messages": [HumanMessage(content="嗨")]})["messages"]), 2)

    def test_bad_score(self):
        self.assertIn("超出", tl.demo_score.invoke({"homework": -1, "lab": 99, "exam": 100}))


if __name__ == "__main__":
    unittest.main()
