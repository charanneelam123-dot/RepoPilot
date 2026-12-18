"""Supplementary edge cases for proposals that cleared the original probes."""

from .behavior import fixture
from pilot.runner import run
import textwrap

EXTRA = {
    "luigi/24": """assert _dict_arg(None,'-D',{'alpha':1,'beta':'c=d'})==['-D','alpha=1','-D','beta=c=d']
assert _dict_arg(None,'-D',None)==[]""",
    "thefuck/21": """assert not match(Cmd(script='',stderr='usage:'))
assert not match(Cmd(script='git stash',stderr=''))
assert match(Cmd(script='git stash extra',stderr='usage:'))""",
    "thefuck/32": """assert not match(Cmd(script='lsblk'),None)
assert not match(Cmd(script='echo ls'),None)
assert not match(Cmd(script='ls -lah /tmp'),None)
assert match(Cmd(script='ls /tmp'),None)""",
    "youtube-dl/11": """assert str_to_int(1.25)==1.25
assert str_to_int('1.2,34')==1234
assert str_to_int(0)==0""",
    "youtube-dl/28": """assert _htmlentity_transform('#x110000')=='&#x110000;'
assert _htmlentity_transform('#x41')=='A'
assert _htmlentity_transform('unknown')=='&unknown;'""",
    "tqdm/7": """assert not RE_SHLEX.findall('alpha-beta-gamma')
assert RE_SHLEX.findall(' --color red -v')==['color','v']""",
    "pandas/76": """class BadType:
    def astype(self,kind):raise TypeError()
assert probe(BadType()) is False
class MissingKey:
    def astype(self,kind):raise KeyError()
try:
    probe(MissingKey())
except KeyError:
    pass
else:
    raise AssertionError('Unexpected suppression of KeyError')""",
}


def stress(key, source):
    inputs = fixture(key, source)
    inputs["test_issue.py"] += "\n" + textwrap.indent(EXTRA[key], "    ") + "\n"
    result = run(inputs)
    if result["code"] == 0 and "test_issue.py::test_issue PASSED" in result["log"]:
        return "passed"
    if result["code"] == 1 and "test_issue.py::test_issue FAILED" in result["log"]:
        return "failed"
    return "blocked"
