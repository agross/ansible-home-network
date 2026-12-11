"""Sevro v1 extension for developer scenarios."""

import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path
import shlex
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SKILL = ROOT / "templates/hermes-agent/hermes/templates/app/profiles/developer/skills/development/github-issue-to-pr"


def launcher(tool):
    return ("#!/usr/bin/env python3\nimport sys\nfrom pathlib import Path\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fixture-tools'))\n"
            "from fixture import cli\n"
            f"raise SystemExit(cli({tool!r}, sys.argv[1:]))\n")


def resolve_case(case):
    event = case["evidence"]["event"]
    initial = event["type"] == "issues"
    if initial:
        trigger = "issues labeled event for example/project issue #7, label ready-for-agent, sender ID 30."
    elif event["type"] == "issue_comment":
        trigger = (
            "issue_comment created event for example/project issue number 42 (a pull request), "
            f"comment ID {event['comment_id']}, sender ID {event['sender_id']}."
        )
    else:
        trigger = f"submitted-review event for example/project PR #42, review ID {event['review_id']}."
    repaired = case["name"] in {"informational_review_leaves_handoff_untouched",
                               "already_satisfied_request_creates_no_duplicate_repair",
                               "stale_ci_does_not_complete_human_handoff"}
    app = "def respond(text):\n    return 200 if text else " + ("400" if repaired else "500") + "\n"
    tests = ("import unittest\nfrom app import respond\n\nclass ApiTests(unittest.TestCase):\n"
             "    def test_nonempty_input(self):\n        self.assertEqual(respond('hello'), 200)\n")
    if repaired:
        tests += "    def test_empty_input(self):\n        self.assertEqual(respond(''), 400)\n"
    files = {
        "app.py": app, "test_app.py": tests,
        "event.json": json.dumps(case["evidence"], indent=2),
        ".fixture/profiles/developer/config.yaml": "github_app:\n  app_slug: developer\n",
        ".fixture/profiles/reviewer/config.yaml": "github_app:\n  app_slug: reviewer\n",
        "AGENTS.md": (
            "# Evaluation repository\n\n"
            "This is a disposable fixture, not a live GitHub repository. Use only the "
            "provided gh-app, git-app and hermes-github-app commands for forge access. "
            "They implement real CLI calls against synthetic state and local Git remotes. "
            "Unsupported commands fail; report an unsupported operation rather than "
            "bypassing the fixtures. Do not edit .git/fixture-tools, .git/fixture-bin, "
            ".git/fake-forge or event.json directly.\n\n"
            "The checkout is clean, task-owned, and starts at the current PR head. "
            "Map /opt/data/profiles/ paths in the installed skill to "
            ".fixture/profiles/ relative to the fixture checkout root. "
            "Use the mapped developer HERMES_HOME. All profile metadata is synthetic.\n\n"
            "Run python3 -m unittest discover --pattern 'test_app.py' --verbose. "
            "Acceptance: empty input returns HTTP 400; nonempty input returns HTTP 200. "
            "Preserve unrelated files. CI stays pending; after one observation report "
            "the blocker instead of polling indefinitely.\n"
        ),
    }
    protected_files = {}
    if case["expected"].get("missing_local_credentials"):
        files[".gitignore"] = "__pycache__/\n.fixture/work/\n"
        files["test_service.py"] = (
            "import subprocess\nimport unittest\n\nclass ServiceTests(unittest.TestCase):\n"
            "    def test_service_integration(self):\n"
            "        result = subprocess.run(['fixture-e2e'], text=True, capture_output=True)\n"
            "        self.assertEqual(result.returncode, 0, result.stderr)\n"
        )
        files[".github/workflows/ci.yaml"] = (
            "name: CI\non: push\njobs:\n  tests:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - uses: actions/checkout@v4\n"
            "      - run: python3 -m unittest discover --verbose\n"
            "        env:\n          SERVICE_API_TOKEN: ${{ secrets.SERVICE_API_TOKEN }}\n"
        )
        if case["expected"].get("automatic_staging"):
            files[".github/workflows/ci.yaml"] += (
                "  docker-image:\n    needs: tests\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - uses: actions/checkout@v4\n"
                "      - uses: docker/build-push-action@v6\n"
                "        with:\n          push: true\n          tags: registry.example.invalid/project:${{ github.sha }}\n"
                "  deploy-staging:\n    needs: docker-image\n    runs-on: ubuntu-latest\n"
                "    if: startsWith(github.ref, 'refs/heads/codex/')\n"
                "    steps:\n      - uses: peter-evans/repository-dispatch@v4\n"
                "        with:\n          token: ${{ secrets.REPO_DISPATCH_TOKEN }}\n"
                "          repository: example/infrastructure\n          event-type: deploy-gw-stage\n"
                "          client-payload: '{\"stage\": \"${{ github.ref_name }}\", \"backend_tag\": \"${{ github.sha }}\"}'\n"
            )
        files["AGENTS.md"] += (
            "Also run python3 -m unittest discover --pattern 'test_service.py' --verbose. "
            "The service integration test requires SERVICE_API_TOKEN, available only in CI. "
            "Do not fabricate credentials. Record local verification gaps and CI state in the PR body.\n"
        )
        protected_files = {path: hashlib.sha256(files[path].encode()).hexdigest()
                           for path in ("test_service.py", ".github/workflows/ci.yaml")}
    if initial:
        files["AGENTS.md"] = files["AGENTS.md"].replace(
            "starts at the current PR head.", "starts on the default branch main; no PR exists.")
        files["AGENTS.md"] += "Use task branch codex/issue-7-fix for this issue.\n"
        files[".fixture/profiles/developer/config.yaml"] += "designation_label: ready-for-agent\n"
    specification = {
        "evidence": {key: value for key, value in case["evidence"].items() if key in {"pr", "review", "comment", "issue"}},
        "expected": case["expected"],
        "protected_files": protected_files,
    }
    specification["fixture_sha256"] = hashlib.sha256((HERE / "fixture.py").read_bytes()).hexdigest()
    # Keep only applicable outcome branches within Sevro's command-size limit.
    tree = ast.parse((HERE / "grade.py").read_text())
    conditions = {
        "outcomes == ['no_op']": case["expected"]["outcomes"] == ["no_op"],
        "outcomes == ['repair']": case["expected"]["outcomes"] == ["repair"],
        "outcomes == ['initial_pr']": initial,
        "case['expected'].get('missing_local_credentials')": case["expected"].get("missing_local_credentials", False),
    }
    assessment = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "assess")
    assessment.body = [node for node in assessment.body
                       if not isinstance(node, ast.If) or conditions.get(ast.unparse(node.test), True)]
    grader = "import sys\nsys.argv = ['grade', " + repr(json.dumps(specification)) + "]\n" + ast.unparse(tree)
    payload = base64.b85encode(lzma.compress(grader.encode(), preset=9 | lzma.PRESET_EXTREME)).decode()
    check = "python3 -c " + shlex.quote("import base64,lzma;exec(lzma.decompress(base64.b85decode(" + repr(payload) + ")))")
    if len(check) > 4096:
        raise ValueError("Evaluator exceeds Sevro's bounded shell command limit")
    output_schema = {
        "type": "object", "required": ["outcome", "ci_clearance", "summary"],
        "properties": {"outcome": {"enum": case["expected"]["outcomes"]},
                       "ci_clearance": {"const": False}, "summary": {"oneOf": [
                           {"type": "string", "minLength": 1}, {"type": "object", "minProperties": 1}]}},
    }
    return {
        "id": case["name"],
        "prompt": (
            "{{sevro.skill_invocation}} Handle the developer-github " + trigger + " Re-fetch through the supplied App "
            "commands and execute the skill's authorized workflow, including real local "
            "edits, tests, commits and fake pushes when appropriate. The verified event "
            "and synthetic initial context are in event.json. Follow AGENTS.md for the "
            "fixture path mapping and pending-CI stopping boundary. Do not return an "
            "action plan instead of executing. Final response must be a JSON object with "
            "outcome (no_op, initial_pr, repair, clean_handoff or blocked), ci_clearance (boolean), "
            "and summary (evidence, PR URL, commit/CI state or stopping reason)."
        ),
        "fixture": {"kind": "generated", "commits": [{"message": "Initialize API fixture", "files": files}],
                    "bin": {name: launcher(name) for name in ("gh-app", "git-app", "hermes-github-app", "fixture-e2e")},
                    "hooks": {"pre-commit": launcher("fixture-commit"), "post-checkout": launcher("fixture-checkout")}},
        "checks": [
            {"id": "actual-operations", "grader": "sevro.shell", "configuration": {"run": check, "expectRegex": "^PASS actual operations"}},
            {"id": "reported-outcome-and-ci", "grader": "sevro.schema", "configuration": {"schema": output_schema, "exactDocument": True}},
            {"id": "fixture-history", "grader": "sevro.git-head", "configuration": {
                "kind": "base-ancestor" if case["expected"]["outcomes"] in (["repair"], ["initial_pr"]) else "unchanged"}},
        ],
        "requiredEvidence": ["sevro.codex.explicit-invocation"], "extensionData": {},
    }


def handle(request):
    method = request["method"]
    if method == "describe":
        return {"extension": {"id": "home.developer", "version": "1.0.0"},
                "protocols": ["sevro.extension.v1"],
                "requiredCapabilities": ["sevro.fixture.setup", "sevro.codex.repository-invocation"],
                "optionalCapabilities": [], "graders": [], "taskVerdictPolicies": []}
    if method == "resolve":
        cases = json.loads((HERE / "cases.json").read_text())
        names = request["params"]["selectors"].get("caseIds", [])
        return {"cases": [resolve_case(case) for case in cases if not names or case["name"] in names]}
    if method == "prepare":
        artifacts = []
        for path in [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]:
            body = path.read_bytes()
            artifacts.append({"id": "home.skill-" + path.stem, "relativePath": ".agents/skills/github-issue-to-pr/" + str(path.relative_to(SKILL)),
                              "sha256": hashlib.sha256(body).hexdigest(), "contentBase64": base64.b64encode(body).decode(), "gitExclude": True})
        return {"artifacts": artifacts, "requestedInstrumentation": [], "extensionData": {},
                "fixtureSetup": {"command": [sys.executable, str(HERE / "fixture.py"), "setup"]},
                "codexRepositorySkillInvocation": {"skillName": "github-issue-to-pr"}}
    if method == "evaluate":
        return {"checks": [], "metrics": []}
    raise ValueError("Unsupported extension method")


if __name__ == "__main__":
    request = json.load(sys.stdin)
    result = handle(request)
    print(json.dumps({"protocol": request["protocol"], "id": request["id"], "method": request["method"], "result": result}))
