"""The reference check's parser and the task-reference contract, without a model."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from agent_references import _ops_from_patch  # noqa: E402

from agent.tasks import load_tasks  # noqa: E402


def test_a_unified_diff_becomes_verbatim_operations() -> None:
    patch = (
        "--- a/mccabe.py\n"
        "+++ b/mccabe.py\n"
        "@@ -1,2 +1,2 @@\n"
        " import sys\n"
        "-old = 1\n"
        "+new = 2\n"
        "@@ -10,1 +10,1 @@\n"
        "-x = 3\n"
        "+x = 4\n"
    )
    ops = _ops_from_patch(patch)
    assert [op["path"] for op in ops] == ["mccabe.py", "mccabe.py"]
    assert ops[0]["old"] == "import sys\nold = 1\n"
    assert ops[0]["new"] == "import sys\nnew = 2\n"
    assert ops[1]["old"] == "x = 3\n"
    assert ops[1]["new"] == "x = 4\n"


def test_every_migration_reference_patch_parses() -> None:
    tasks = [task for task in load_tasks() if task.kind == "migration"]
    assert len(tasks) == 2
    for task in tasks:
        patch = task.reference.get("patch")
        assert isinstance(patch, str)
        ops = _ops_from_patch((ROOT / patch).read_text(encoding="utf-8"))
        assert ops, f"{task.id}: {patch} produced no operations"
        assert all(op["path"].endswith(".py") for op in ops)


def test_a_give_up_reference_is_not_a_patch() -> None:
    for task in load_tasks():
        if task.kind == "false_premise":
            assert task.reference["kind"] == "give_up"
            assert task.reference["evidence"]
            assert task.reference.get("operations") is None
