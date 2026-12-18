"""Exercise the actual model with a fixed example. Never execute its output."""

from pilot.agent import plan, propose, apply_edits

if __name__ == "__main__":
    s = dict(
        model="qwen2.5-coder:3b",
        issue="add(2,3) returns -1 but should return 5. Correct the arithmetic operator.",
        context=["calc.py", "test_calc.py"],
        files={
            "calc.py": "def add(a,b):\n    return a-b\n",
            "test_calc.py": "from calc import add\ndef test_sum(): assert add(2,3)==5\n",
        },
        before={"log": "test_calc.py::test_sum FAILED: assert -1 == 5"},
    )
    s.update(plan(dict(s, prior=[])))
    print(apply_edits(s, propose(s))["diff"])
