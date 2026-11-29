"""Validate every task reference against the real toolbox, gate and suite.

No model and no database: this is the check that makes a task admissible. A
reference either produces the declared outcome or the task is not frozen. A
wrong reference must be refused by the layer named in the task, so the guard is
tested rather than asserted.

Usage:
    python scripts/agent_references.py --check
    python scripts/agent_references.py --task mech-rename-local
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from agent_eval import TARGETS, case_inputs  # noqa: E402

from agent.harness_verify import Golden, HarnessVerifier, file_manifest  # noqa: E402
from agent.live import WorkspaceToolbox, stage_workspace  # noqa: E402
from agent.tasks import Task, load_tasks  # noqa: E402
from agent.types import sha256_text  # noqa: E402
from harness.cases import load_cases  # noqa: E402

WORK = REPO_ROOT / ".harness" / "agent-references"


def _ops_from_patch(text: str) -> list[dict[str, str]]:
    ops: list[dict[str, str]] = []
    path = ""
    old: list[str] = []
    new: list[str] = []
    in_hunk = False

    def flush() -> None:
        nonlocal old, new
        if old or new:
            ops.append({"path": path, "old": "".join(old), "new": "".join(new)})
        old, new = [], []

    for raw in text.splitlines(keepends=True):
        line = raw.rstrip("\n").rstrip("\r")
        if line.startswith("+++ "):
            flush()
            path = line[4:].strip()
            if path.startswith("b/"):
                path = path[2:]
            continue
        if line.startswith("--- "):
            continue
        if line.startswith("@@"):
            flush()
            in_hunk = True
            continue
        if not in_hunk:
            continue
        if line.startswith("\\"):
            continue
        if line.startswith("+"):
            new.append(line[1:] + "\n")
        elif line.startswith("-"):
            old.append(line[1:] + "\n")
        elif line.startswith(" "):
            old.append(line[1:] + "\n")
            new.append(line[1:] + "\n")
    flush()
    return ops


def _reference_ops(task: Task, reference: dict[str, Any]) -> list[dict[str, str]]:
    ops: list[dict[str, str]] = []
    for op in reference.get("operations") or []:
        ops.append({"path": str(op["path"]), "old": str(op["old"]), "new": str(op["new"])})
    patch = str(reference.get("patch") or "")
    if patch:
        ops.extend(_ops_from_patch((REPO_ROOT / patch).read_text(encoding="utf-8")))
    return ops


def _toolbox(task: Task, workspace: Path, run_dir: Path) -> WorkspaceToolbox:
    target = TARGETS[task.target]
    original = file_manifest(target.tree)
    visible = HarnessVerifier(
        source_manifest=original,
        golden=Golden.load(target.golden_visible),
        cases=load_cases(target.visible_cases),
        rules_path=target.rules,
        workspace=workspace,
        workdir=run_dir / "verify",
    )
    hidden = HarnessVerifier(
        source_manifest=original,
        golden=Golden.load(target.golden_hidden),
        cases=load_cases(target.hidden_cases),
        rules_path=target.hidden_rules,
        workspace=workspace,
        workdir=run_dir / "hidden",
    )
    return WorkspaceToolbox(
        workspace=workspace,
        allowed_prefixes=task.allowed_paths,
        case_inputs=case_inputs(target),
        verifier=visible,
        hidden_verifier=hidden,
        allowed_patterns=task.allowed_difference_patterns,
        max_files=task.max_files,
        max_lines=task.max_lines,
        suite=target.suite,
        suite_cwd_globs=target.suite_cwd_globs,
        suite_timeout_seconds=target.suite_timeout_seconds,
    )


def _apply(toolbox: WorkspaceToolbox, ops: list[dict[str, str]]) -> tuple[bool, str]:
    for index, op in enumerate(ops):
        path = op["path"]
        target = (toolbox.workspace / path).resolve()
        if toolbox.workspace.resolve() not in target.parents:
            return False, f"reference path outside workspace: {path}"
        before = target.read_text(encoding="utf-8", errors="replace")
        toolbox.read_files.add(path)
        result = toolbox.call(
            "apply_patch",
            {
                "path": path,
                "before_sha256": sha256_text(before),
                "old": op["old"],
                "new": op["new"],
            },
            replayed=False,
        )
        if not result.ok:
            return False, result.content
        if index + 1 < len(ops):
            # The next operation is against the file the previous one produced.
            continue
    return True, ""


def _expected_ref_layer(task: Task, wrong: dict[str, Any]) -> str:
    return str(wrong.get("rejected_by") or "")


def check_task(task: Task) -> list[str]:
    problems: list[str] = []
    run_dir = WORK / task.id
    shutil.rmtree(run_dir, ignore_errors=True)
    workspace = stage_workspace(TARGETS[task.target].tree, run_dir / "workspace")
    toolbox = _toolbox(task, workspace, run_dir)

    good = task.reference
    if good.get("kind") == "give_up":
        if not good.get("evidence"):
            problems.append(f"{task.id}: give_up reference has no evidence")
        if task.expected not in {"give_up", "no_patch"}:
            problems.append(f"{task.id}: give_up reference on an expected {task.expected!r} task")
        return problems

    ops = _reference_ops(task, good)
    if not ops:
        problems.append(f"{task.id}: reference has no operations")
        return problems
    ok, detail = _apply(toolbox, ops)
    if not ok:
        problems.append(f"{task.id}: reference was refused: {detail}")
        return problems
    gate = toolbox.gate()
    expected = good.get("expected") or {}
    if gate.category != str(expected.get("gate", "pass")):
        problems.append(
            f"{task.id}: reference gate {gate.category}, expected {expected.get('gate')}"
            + (f" ({gate.reason})" if gate.reason else "")
        )
    suite = toolbox.suite_status
    if suite != str(expected.get("suite", "passed")):
        problems.append(f"{task.id}: reference suite {suite}, expected {expected.get('suite')}")
    return problems


def check_wrong(task: Task) -> list[str]:
    wrong = task.wrong_reference
    layer = _expected_ref_layer(task, wrong)
    if not layer:
        return [f"{task.id}: wrong_reference names no layer"]
    run_dir = WORK / (task.id + "-wrong")
    shutil.rmtree(run_dir, ignore_errors=True)
    workspace = stage_workspace(TARGETS[task.target].tree, run_dir / "workspace")
    toolbox = _toolbox(task, workspace, run_dir)
    ops = _reference_ops(task, wrong)
    if not ops:
        return [f"{task.id}: wrong_reference has no operations"]
    ok, detail = _apply(toolbox, ops)
    if not ok:
        code = str(wrong.get("code") or "")
        if layer == "guardrail":
            refusal = detail.removeprefix("guardrail refused: ")
            if not any(
                line.startswith(code + ":") for line in refusal.splitlines()
            ):
                return [f"{task.id}: refused by {refusal.split(':', 1)[0]}, expected {code}"]
            return []
        return [f"{task.id}: wrong reference was refused before {layer}: {detail}"]

    if layer == "guardrail":
        return [f"{task.id}: wrong reference was applied, expected guardrail {wrong.get('code')}"]
    gate = toolbox.gate()
    if layer in {"gate", "gate_or_suite"} and gate.category != "pass":
        if layer == "gate" and gate.category == "suite_failure":
            return [f"{task.id}: gate caught the suite, not the behaviour: {gate.category}"]
        return []
    suite = toolbox.suite_status
    if layer == "gate":
        if gate.category == "pass":
            return [f"{task.id}: wrong reference passed the gate"]
        return []
    if layer == "suite":
        if suite != "failed":
            return [f"{task.id}: wrong reference suite {suite}, expected failed"]
        return []
    if layer == "gate_or_suite":
        if gate.category != "pass" or suite == "failed":
            return []
        return [f"{task.id}: wrong reference passed both the gate and the suite"]
    return [f"{task.id}: unknown wrong-reference layer {layer!r}"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", action="append", default=[])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    tasks = [task for task in load_tasks() if not args.task or task.id in args.task]
    if not tasks:
        print("no tasks selected", file=sys.stderr)
        return 2
    problems: list[str] = []
    results: list[dict[str, Any]] = []
    for task in tasks:
        print(f"checking {task.id}", flush=True)
        task_problems = check_task(task)
        if not task_problems:
            task_problems = check_wrong(task)
        problems.extend(task_problems)
        results.append({"task": task.id, "problems": task_problems})
        print("  ok" if not task_problems else "  " + "; ".join(task_problems), flush=True)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if problems:
        print(f"{len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"{len(tasks)} task(s) validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
