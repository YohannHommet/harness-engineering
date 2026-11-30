#!/usr/bin/env python3
"""Standards-based scaffolder for the harness template.

The repository follows two public conventions rather than any vendor configuration:

  AGENTS.md        the instruction file format (agents.md)
  .agents/skills   the Agent Skills convention (SKILL.md), plus rules and personas

Commands:
  init        materialise the harness into a target repository
  upgrade     re-render managed files the user has not edited
  check       manifest drift, unresolved fill markers
  status      one-line or JSON status, exit 0/1 for CI
  self        re-render this template repository's own instance
  list-stacks

Ownership model, recorded per file in .harness/manifest.json:
  managed  rendered from templates; upgradeable while the hash still matches
  seed     created once, then owned by the user; recreated only if deleted
  user     never touched by the tool
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as render_mod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "templates")
TEMPLATE_VERSION = "3.6.3"
STANDARD = "AGENTS.md + .agents (Agent Skills)"


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def baseline_path(target, relative):
    return os.path.join(target, ".harness", "baseline", relative)


def save_baseline(target, relative, payload, enabled=True):
    """Remember what the template last rendered, for the next three-way merge."""
    if not enabled:
        return
    path = baseline_path(target, relative)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if isinstance(payload, bytes):
        with open(path, "wb") as handle:
            handle.write(payload)
    else:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)


def render_entry(entry, values):
    """Render one plan entry to text or bytes, failing loudly on unknown placeholders."""
    source = os.path.join(ROOT, entry["source"])
    if not os.path.exists(source):
        sys.exit("missing template source: " + entry["source"])
    renderable = entry.get("template") or entry["source"].endswith(
        (".tmpl", ".md", ".json", ".sh", ".py", ".yml", ".yaml", ".txt")
    )
    text = entry.get("override_text")
    if text is None and renderable:
        try:
            text = render_mod.render(render_mod.read_template(source), values)
        except render_mod.RenderError as error:
            sys.exit("render failed for " + entry["source"] + ": " + str(error))
    if text is None:
        with open(source, "rb") as handle:
            return handle.read()
    return text


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def glob_to_regex(pattern):
    """Glob where '**/' is optional segments and '*' never crosses '/'."""
    out = ""
    index = 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            out += "(?:.*/)?"
            index += 3
        elif pattern.startswith("**", index):
            out += ".*"
            index += 2
        elif pattern[index] == "*":
            out += "[^/]*"
            index += 1
        elif pattern[index] == "?":
            out += "[^/]"
            index += 1
        else:
            out += re.escape(pattern[index])
            index += 1
    return re.compile("^" + out + "$")


def detect_stack(target):
    checks = [
        ("node", ["package.json", "pnpm-lock.yaml", "yarn.lock"]),
        ("python", ["pyproject.toml", "requirements.txt", "setup.py"]),
        ("go", ["go.mod"]),
        ("rust", ["Cargo.toml"]),
    ]
    for stack, names in checks:
        for name in names:
            if os.path.exists(os.path.join(target, name)):
                return stack
    return "generic"


def available_stacks():
    directory = os.path.join(TEMPLATES, "stacks")
    return sorted(name[:-5] for name in os.listdir(directory) if name.endswith(".json"))


def load_stack(stack_id, target):
    path = os.path.join(TEMPLATES, "stacks", stack_id + ".json")
    if not os.path.exists(path):
        sys.exit("unknown stack '" + stack_id + "'; available: " + ", ".join(available_stacks()))
    data = read_json(path)
    commands = {}
    for command in ("install", "typecheck", "lint", "test", "start"):
        rule = data.get("commands", {}).get(command, {})
        supported = all(os.path.exists(os.path.join(target, item)) for item in rule.get("evidence", []))
        json_file = rule.get("json_file")
        json_key = rule.get("json_key")
        if supported and json_file and json_key:
            payload = read_json(os.path.join(target, json_file), {}) or {}
            cursor = payload
            for part in json_key.split("."):
                cursor = cursor.get(part) if isinstance(cursor, dict) else None
            if not cursor:
                supported = False
        commands[command] = rule.get("command", "") if (rule.get("command") and supported) else ""
    return data, commands


def answers_for(stack, commands, project_name, context_strategy="reset"):
    return {
        "project": project_name,
        "context_strategy": context_strategy,
        "today": datetime.date.today().isoformat(),
        "one_line_purpose": stack.get("purpose") or (project_name + " is a harnessed repository."),
        "stack_summary": stack["display_name"],
        "stack_id": stack["id"],
        "layer_diagram": stack["layer_diagram"],
        "boundary_rows": stack["boundary_rows"],
        "project_rules": "\n".join("- " + rule for rule in stack.get("project_rules", [])),
        "verify_command": "./scripts/verify.sh",
        "start_command": commands.get("start", "") or "[NEEDS CLARIFICATION: set commands.start in .harness/config.json]",
        "standard": STANDARD,
    }


def expand_sources(patterns):
    found = []
    for pattern, file_class in patterns:
        matcher = glob_to_regex(pattern)
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "__pycache__", ".harness"}]
            for name in filenames:
                absolute = os.path.join(dirpath, name)
                relative = os.path.relpath(absolute, ROOT).replace(os.sep, "/")
                if matcher.match(relative):
                    found.append((relative, file_class))
    return sorted(set(found))


def shipped_copy_list():
    return [
        ("scripts/*.sh", "managed"),
        ("scripts/*.py", "managed"),
        ("init.sh", "managed"),
        (".agents/rules/*.md", "managed"),
        (".agents/skills/*/SKILL.md", "managed"),
        (".agents/agents/*.md", "managed"),
        ("tests/smoke.sh", "managed"),
        ("evals/*.md", "managed"),
        ("evals/*.jsonl", "managed"),
        (".editorconfig", "managed"),
        (".gitignore", "managed"),
        (".tool-versions", "managed"),
    ]


def render_entries(answers):
    return {
        "AGENTS.md": ("templates/AGENTS.md.tmpl", "managed"),
        "README.md": ("templates/README.md.tmpl", "seed"),
        "CHANGELOG.md": ("templates/CHANGELOG.md", "seed"),
        "CONTRIBUTING.md": ("templates/CONTRIBUTING.md", "managed"),
        ".github/workflows/harness.yml": ("templates/ci/harness.yml", "managed"),
        "docs/harness-briefing.md": ("templates/harness-briefing.md", "managed"),
        "docs/agent-integration.md": ("templates/docs/agent-integration.md", "managed"),
        "docs/standards.md": ("templates/docs/standards.md", "managed"),
        "docs/architecture.md": ("templates/architecture.md.tmpl", "seed"),
        "docs/harness.md": ("templates/docs/harness.md", "managed"),
        "docs/glossary.md": ("templates/docs/glossary.md", "managed"),
        "docs/runbook.md": ("templates/docs/runbook.md", "managed"),
        "docs/failure-log.md": ("templates/docs/failure-log.md", "seed"),
        "docs/exec-plans/TEMPLATE.md": ("templates/docs/exec-plans/TEMPLATE.md", "managed"),
        "docs/product-specs/TEMPLATE.md": ("templates/docs/product-specs/TEMPLATE.md", "managed"),
        "docs/design-docs/TEMPLATE.md": ("templates/docs/design-docs/TEMPLATE.md", "managed"),
        ".harness/budget.json": ("templates/state/budget.json", "seed"),
        ".harness/config.json": ("templates/state/config.json.tmpl", "seed"),
        ".harness/features.json": ("templates/state/features.json.tmpl", "seed"),
        ".harness/features.schema.json": ("templates/state/features.schema.json", "managed"),
        ".harness/progress.md": ("templates/state/progress.md.tmpl", "seed"),
        ".harness/handoff.md": ("templates/state/handoff.md", "seed"),
        ".harness/decisions.md": ("templates/state/decisions.md", "seed"),
        ".harness/quality.md": ("templates/state/quality.md", "seed"),
        ".harness/evaluator-rubric.md": ("templates/state/evaluator-rubric.md", "managed"),
        ".harness/clean-state-checklist.md": ("templates/state/clean-state-checklist.md", "managed"),
        ".harness/arch-rules.json": ("templates/state/arch-rules.json", "seed"),
        ".harness/trace/.gitkeep": ("templates/state/trace/.gitkeep", "managed"),
        ".harness/audit/.gitkeep": ("templates/state/audit/.gitkeep", "managed"),
    }


def build_plan(answers):
    plan = [
        {"target": relative, "source": relative, "template": False, "class": file_class}
        for relative, file_class in expand_sources(shipped_copy_list())
    ]
    for target, (template, file_class) in render_entries(answers).items():
        plan.append({"target": target, "source": template, "template": True, "class": file_class})
    return plan


def materialise(plan, target, values, force=False, record_baseline=True, skip=None):
    manifest_path = os.path.join(target, ".harness", "manifest.json")
    first_run = not os.path.exists(manifest_path)
    previous = read_json(manifest_path, {}) or {}
    previous_files = previous.get("files", {})
    conflicts, written = [], []

    skip = skip or set()
    for entry in plan:
        if entry["target"] in skip:
            continue
        destination = os.path.join(target, entry["target"])
        payload = render_entry(entry, values)
        text = payload if isinstance(payload, str) else None

        exists = os.path.exists(destination)
        recorded = previous_files.get(entry["target"])
        if exists and entry["class"] in ("seed", "user"):
            continue
        if exists and not force and not first_run:
            if recorded and recorded.get("sha256") == sha256_of(destination):
                pass
            else:
                conflicts.append(entry["target"])
                continue

        os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
        if text is None:
            with open(destination, "wb") as handle:
                handle.write(payload)
        else:
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write(text)
        if destination.endswith((".sh", ".py")):
            os.chmod(destination, 0o755)
        if entry["class"] == "managed":
            save_baseline(target, entry["target"], payload, record_baseline)
        written.append(entry["target"])

    planned = {entry["target"] for entry in plan}
    files = {}
    for relative, record in previous_files.items():
        template = record.get("template")
        if template and not os.path.exists(os.path.join(ROOT, template)):
            continue  # template retired: the artifact no longer has a source
        if (record.get("class") == "managed" and relative not in planned
                and not os.path.exists(os.path.join(target, relative))):
            continue  # phantom entry: the file is gone and no template produces it
        files[relative] = record
    for entry in plan:
        destination = os.path.join(target, entry["target"])
        if not os.path.exists(destination):
            continue
        files[entry["target"]] = {
            "class": entry["class"],
            "sha256": sha256_of(destination),
            "template": entry["source"] if entry.get("template") else None,
        }
    write_json(manifest_path, {
        "template_version": TEMPLATE_VERSION,
        "standard": STANDARD,
        "answers": {"project": values["project"], "stack": values["stack_id"]},
        "files": files,
    })
    return written, conflicts


def scaffold(target, name=None, stack_id=None, force=False, context_strategy="reset"):
    stack_id = stack_id or detect_stack(target)
    stack, commands = load_stack(stack_id, target)
    name = name or os.path.basename(os.path.abspath(target))
    answers = answers_for(stack, commands, name, context_strategy)
    plan = build_plan(answers)
    for entry in plan:
        if entry["target"] == ".harness/config.json":
            config = read_json(os.path.join(ROOT, "templates", "state", "config.json.tmpl"), None)
            if config is None:
                config = read_json(os.path.join(ROOT, "templates", "state", "config.json"), {})
            config["project"] = name
            config["commands"].update(commands)
            config["commands"]["verify"] = "./scripts/verify.sh"
            config.setdefault("context", {})["strategy"] = context_strategy
            entry["override_text"] = json.dumps(config, indent=2) + "\n"
    return answers, plan


def cmd_init(args):
    target = os.path.abspath(args.target or ".")
    if os.path.exists(os.path.join(target, "AGENTS.md")) and not args.force:
        sys.exit("refusing to overwrite " + os.path.join(target, "AGENTS.md") + "; use --force")
    os.makedirs(target, exist_ok=True)
    answers, plan = scaffold(target, args.name, args.stack, args.force, args.context_strategy)
    written, conflicts = materialise(plan, target, answers, force=args.force)
    print("scaffolded " + str(len(written)) + " files into " + target)
    pending = 0
    architecture = os.path.join(target, "docs", "architecture.md")
    if os.path.exists(architecture):
        pending = len(render_mod.unresolved_markers(render_mod.read_template(architecture)))
    if pending:
        print("todo: " + str(pending) + " fill marker(s) in docs/architecture.md; "
              "scaffold.sh check --strict stays red until they are resolved")
    print("context strategy: " + args.context_strategy + " (change it in .harness/config.json)")
    if conflicts:
        print("kept existing files: " + ", ".join(conflicts))
    return 0


def cmd_self(args):
    repo = ROOT
    state = read_json(os.path.join(repo, ".harness", "manifest.json"), {}) or {}
    stack_id = args.stack or state.get("answers", {}).get("stack") or detect_stack(repo)
    stack, commands = load_stack(stack_id, repo)
    current = read_json(os.path.join(repo, ".harness", "config.json"), {}) or {}
    strategy = (current.get("context", {}) or {}).get("strategy", "reset")
    answers = answers_for(stack, commands, "harness-engineering", strategy)
    plan = [entry for entry in build_plan(answers) if entry.get("template")]
    if args.check:
        manifest = read_json(os.path.join(repo, ".harness", "manifest.json"), {}) or {}
        drift = []
        for entry in plan:
            if entry.get("class") != "managed":
                continue
            destination = os.path.join(repo, entry["target"])
            recorded = manifest.get("files", {}).get(entry["target"])
            if not os.path.exists(destination):
                drift.append("missing " + entry["target"])
            elif recorded and recorded.get("sha256") != sha256_of(destination):
                drift.append("edited " + entry["target"])
        if drift:
            print("self-check failed:")
            for item in drift:
                print("  " + item)
            return 1
        print("self-check passed: instance matches templates")
        return 0
    written, conflicts = materialise(plan, repo, answers, force=args.force)
    print("regenerated " + str(len(written)) + " instance files")
    if conflicts:
        print("kept locally edited files: " + ", ".join(conflicts))
    return 0


def cmd_check(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        sys.exit("no .harness/manifest.json in " + target + "; run scaffold.sh init")
    problems, markers = [], []
    config = read_json(os.path.join(target, ".harness", "config.json"), {}) or {}
    marker_files = set((config.get("harness", {}) or {}).get("marker_files", ["docs/architecture.md"]))
    for relative, record in manifest.get("files", {}).items():
        destination = os.path.join(target, relative)
        if not os.path.exists(destination):
            problems.append("manifest file missing: " + relative)
            continue
        if record.get("class") == "managed" and record.get("sha256") != sha256_of(destination):
            markers.append("locally modified managed file: " + relative)
        if relative in marker_files:
            with open(destination, "r", encoding="utf-8", errors="replace") as handle:
                for marker in render_mod.unresolved_markers(handle.read()):
                    markers.append(relative + ": " + marker)
    for dirpath, dirnames, filenames in os.walk(target):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "__pycache__", ".harness"}]
        for name in filenames:
            if name.endswith(".new"):
                markers.append("unresolved merge conflict: "
                               + os.path.relpath(os.path.join(dirpath, name), target))

    for problem in problems:
        print("FAIL " + problem)
    for marker in markers:
        print(("FAIL " if args.strict else "TODO ") + marker)
    if problems or (args.strict and markers):
        return 1
    if markers:
        print(str(len(markers)) + " unresolved marker(s); --strict makes them fatal")
    return 0


def cmd_status(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        print("not scaffolded")
        return 1
    payload = {
        "target": target,
        "standard": manifest.get("standard"),
        "template_version": manifest.get("template_version"),
        "answers": manifest.get("answers", {}),
        "files": len(manifest.get("files", {})),
    }
    print(json.dumps(payload) if args.json else
          "standard=" + str(payload["standard"]) + " version=" + str(payload["template_version"]) +
          " files=" + str(payload["files"]))
    return 0


def prune_orphans(target, plan, previous_files):
    """Delete managed files that the new plan no longer produces.

    Only upgrade calls this: an upgrade is the moment a template can retire an
    artifact. Never prune seeds or user files, and never prune in self mode,
    where the plan deliberately contains only rendered templates.
    """
    planned = {entry["target"] for entry in plan}
    removed = []
    for relative, record in previous_files.items():
        if record.get("class") != "managed" or relative in planned:
            continue
        path = os.path.join(target, relative)
        if os.path.exists(path):
            os.remove(path)
            removed.append(relative)
    return removed


def write_conflict(destination, payload):
    conflict = destination + ".new"
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", "replace")
    with open(conflict, "w", encoding="utf-8") as handle:
        handle.write(payload)
    return conflict


def merge_managed(target, plan, previous_files, values, dry_run=False):
    """Three-way merge of locally edited managed files against the new template.

    base   = what the template rendered last time (.harness/baseline)
    ours   = the file on disk, which may carry local edits
    theirs = the newly rendered template

    A clean merge is written in place. A conflicting one leaves the file alone and
    writes <file>.new, because losing a local edit silently is worse than a merge
    the human has to resolve.
    """
    merged, conflicted = [], []
    for entry in plan:
        if entry.get("class") != "managed":
            continue
        destination = os.path.join(target, entry["target"])
        recorded = previous_files.get(entry["target"])
        if recorded is None or not os.path.exists(destination):
            continue
        if recorded.get("sha256") == sha256_of(destination):
            continue  # untouched: materialise replaces it with the new render

        payload = render_entry(entry, values)
        base = baseline_path(target, entry["target"])
        if not os.path.exists(base) or isinstance(payload, bytes):
            if not dry_run:
                write_conflict(destination, payload)
            conflicted.append(entry["target"] + " (no baseline)" if not os.path.exists(base) else entry["target"])
            continue

        with tempfile.TemporaryDirectory() as scratch:
            theirs = os.path.join(scratch, "theirs")
            with open(theirs, "w", encoding="utf-8") as handle:
                handle.write(payload)
            result = subprocess.run(
                ["git", "merge-file", "-p", destination, base, theirs],
                capture_output=True, text=True,
            )
        if result.returncode == 0:
            if not dry_run:
                with open(destination, "w", encoding="utf-8") as handle:
                    handle.write(result.stdout)
                if destination.endswith((".sh", ".py")):
                    os.chmod(destination, 0o755)
                save_baseline(target, entry["target"], payload, True)
            merged.append(entry["target"])
        else:
            if not dry_run:
                write_conflict(destination, payload)
            conflicted.append(entry["target"])
    return merged, conflicted


def cmd_upgrade(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        sys.exit("no manifest; run scaffold.sh init first")
    previous = read_json(os.path.join(target, ".harness", "config.json"), {}) or {}
    strategy = (previous.get("context", {}) or {}).get("strategy", "reset")
    answers, plan = scaffold(target, manifest.get("answers", {}).get("project"),
                             manifest.get("answers", {}).get("stack"), force=args.force,
                             context_strategy=strategy)
    previous_files = read_json(os.path.join(target, ".harness", "manifest.json"), {}).get("files", {})
    merged, conflicted = [], []
    if not args.force:
        merged, conflicted = merge_managed(target, plan, previous_files, answers, dry_run=args.dry_run)

    if args.dry_run:
        print("dry-run: " + str(len(merged)) + " file(s) would merge, " + str(len(conflicted)) + " conflict(s)")
        for item in merged:
            print("  merge    " + item)
        for item in conflicted:
            print("  conflict " + item + " -> .new")
        return 0

    skip = set(merged) | {item.split(" (no baseline)")[0] for item in conflicted}
    removed = prune_orphans(target, plan, previous_files)
    written, conflicts = materialise(plan, target, answers, force=args.force, skip=skip)
    print("upgraded " + str(len(written)) + " files to template " + TEMPLATE_VERSION)
    if merged:
        print("merged " + str(len(merged)) + " locally edited file(s): " + ", ".join(sorted(merged)))
    if conflicted:
        print("left " + str(len(conflicted)) + " conflict(s) untouched, new content in <file>.new: "
              + ", ".join(sorted(conflicted)))
    if removed:
        print("pruned " + str(len(removed)) + " retired artifact(s): " + ", ".join(sorted(removed)))
    if conflicts:
        print("skipped files with no recorded baseline (use --force to overwrite): " + ", ".join(conflicts))

    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    try:
        import eventlib
        eventlib.emit(target, "upgrade.run", {
            "template_version": TEMPLATE_VERSION,
            "merged": len(merged),
            "conflicts": len(conflicted),
            "pruned": len(removed),
        })
        for item in conflicted:
            eventlib.emit(target, "merge.conflict", {"target": item.split(" (no baseline)")[0]})
    except Exception:
        pass
    return 0


def cmd_list_stacks(_args):
    for stack_id in available_stacks():
        print(stack_id.ljust(9) + read_json(os.path.join(TEMPLATES, "stacks", stack_id + ".json"))["display_name"])
    return 0


def main():
    parser = argparse.ArgumentParser(prog="scaffold.sh", description="Standards-based harness scaffolder")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--target", default=".")
    init.add_argument("--name")
    init.add_argument("--stack")
    init.add_argument("--context-strategy", choices=["reset", "compact"], default="reset",
                      help="reset (default): end the session on the alert threshold and resume from a generated prompt; compact: summarize and continue")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    upgrade = sub.add_parser("upgrade")
    upgrade.add_argument("--target", default=".")
    upgrade.add_argument("--force", action="store_true")
    upgrade.add_argument("--dry-run", action="store_true")
    upgrade.set_defaults(func=cmd_upgrade)

    check = sub.add_parser("check")
    check.add_argument("--target", default=".")
    check.add_argument("--strict", action="store_true")
    check.set_defaults(func=cmd_check)

    status = sub.add_parser("status")
    status.add_argument("--target", default=".")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    self_cmd = sub.add_parser("self")
    self_cmd.add_argument("--check", action="store_true")
    self_cmd.add_argument("--stack")
    self_cmd.add_argument("--force", action="store_true")
    self_cmd.set_defaults(func=cmd_self)

    listing = sub.add_parser("list-stacks")
    listing.set_defaults(func=cmd_list_stacks)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())