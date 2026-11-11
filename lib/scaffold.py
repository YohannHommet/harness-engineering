#!/usr/bin/env python3
"""Provider-aware scaffolder for the harness template.

Commands:
  init          materialise the harness into a target project
  switch        change the provider of an existing scaffold
  upgrade       re-render managed files that the user has not edited
  check         provider contract, manifest drift and unresolved markers
  status        one-line or JSON status, exit 0/1 for CI
  self          re-render this template repository's own instance
  list-providers

Ownership model (per file, recorded in .harness/manifest.json):
  managed  rendered from templates; upgradeable when the hash still matches
  seed     created once, then owned by the user; recreated only if deleted
  user     never touched by the tool
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import provider as provider_mod
import render as render_mod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "templates")


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def load_stack(stack_id, target):
    path = os.path.join(TEMPLATES, "stacks", stack_id + ".json")
    if not os.path.exists(path):
        sys.exit("unknown stack '" + stack_id + "'; available: " +
                 ", ".join(sorted(f[:-5] for f in os.listdir(os.path.join(TEMPLATES, "stacks")) if f.endswith(".json"))))
    data = read_json(path)
    # Only claim a command when its evidence exists in the target: a guessed command
    # that fails on a fresh project makes the first verify red for no reason.
    commands = {}
    for command in ("install", "typecheck", "lint", "test", "start"):
        rule = data.get("commands", {}).get(command, {})
        evidence = rule.get("evidence", [])
        command_line = rule.get("command", "")
        supported = True
        for item in evidence:
            if not os.path.exists(os.path.join(target, item)):
                supported = False
        json_file = rule.get("json_file")
        json_key = rule.get("json_key")
        if supported and json_file and json_key:
            payload = read_json(os.path.join(target, json_file), {}) or {}
            cursor = payload
            for part in json_key.split("."):
                cursor = cursor.get(part) if isinstance(cursor, dict) else None
            if not cursor:
                supported = False
        commands[command] = command_line if (command_line and supported) else ""
    return data, commands


def answers_for(profile, stack, commands, project_name):
    return {
        "project": project_name,
        "today": datetime.date.today().isoformat(),
        "one_line_purpose": stack.get("purpose") or (project_name + " is a harnessed repository."),
        "stack_summary": stack["display_name"],
        "stack_id": stack["id"],
        "layer_diagram": stack["layer_diagram"],
        "boundary_rows": stack["boundary_rows"],
        "verify_command": "./scripts/verify.sh",
        "start_command": commands.get("start", "") or "[NEEDS CLARIFICATION: set commands.start in .harness/config.json]",
        "host_pointer": provider_mod.host_pointer(profile),
        "provider": profile["id"],
        "provider_display": profile["display_name"],
        "project_rules": "\n".join("- " + rule for rule in stack.get("project_rules", [])),
    }


def shipped_copy_list():
    """Files copied verbatim from the template repository."""
    return [
        ("scripts/**/*.sh", "managed"),
        ("scripts/**/*.py", "managed"),
        ("init.sh", "managed"),
        (".agents/rules/*.md", "managed"),
        (".agents/skills/*/SKILL.md", "managed"),
        (".agents/agents/*.md", "managed"),
        ("tests/smoke.sh", "managed"),
        (".editorconfig", "managed"),
        (".gitignore", "managed"),
        (".tool-versions", "managed"),

        ("evals/*.md", "managed"),
        ("evals/*.jsonl", "managed"),
    ]


def glob_to_regex(pattern):
    """Translate a glob where '**/' is optional path segments and '*' never crosses '/'."""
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


def render_entries(profile, answers):
    """Target path -> (template path, class)."""
    entries = {
        "AGENTS.md": ("templates/AGENTS.md.tmpl", "managed"),
        "README.md": ("templates/README.md.tmpl", "seed"),
        "docs/harness-briefing.md": ("templates/harness-briefing.md", "managed"),
        ".github/workflows/harness.yml": ("templates/ci/harness.yml", "managed"),
        ".harness/trace/.gitkeep": ("templates/state/trace/.gitkeep", "managed"),
        ".harness/audit/.gitkeep": ("templates/state/audit/.gitkeep", "managed"),
        "docs/architecture.md": ("templates/architecture.md.tmpl", "seed"),
        "docs/harness.md": ("templates/docs/harness.md", "managed"),
        "docs/glossary.md": ("templates/docs/glossary.md", "managed"),
        "docs/runbook.md": ("templates/docs/runbook.md", "managed"),
        "docs/failure-log.md": ("templates/docs/failure-log.md", "seed"),
        "docs/exec-plans/TEMPLATE.md": ("templates/docs/exec-plans/TEMPLATE.md", "managed"),
        "docs/product-specs/TEMPLATE.md": ("templates/docs/product-specs/TEMPLATE.md", "managed"),
        "docs/design-docs/TEMPLATE.md": ("templates/docs/design-docs/TEMPLATE.md", "managed"),
        ".harness/budget.json": ("templates/state/budget.json", "managed"),
        ".harness/config.json": ("templates/state/config.json.tmpl", "managed"),
        ".harness/features.json": ("templates/state/features.json.tmpl", "seed"),
        ".harness/progress.md": ("templates/state/progress.md.tmpl", "seed"),
        ".harness/handoff.md": ("templates/state/handoff.md", "seed"),
        ".harness/decisions.md": ("templates/state/decisions.md", "seed"),
        ".harness/quality.md": ("templates/state/quality.md", "seed"),
        ".harness/evaluator-rubric.md": ("templates/state/evaluator-rubric.md", "managed"),
        ".harness/clean-state-checklist.md": ("templates/state/clean-state-checklist.md", "managed"),
        ".harness/arch-rules.json": ("templates/state/arch-rules.json", "managed"),
        ".harness/features.schema.json": ("templates/state/features.schema.json", "managed"),
    }
    for doc in profile["docs"]:
        entries["docs/" + doc] = ("templates/" + doc, "managed")
    for extra in profile["extras"]:
        entries[extra["target"]] = ("templates/" + extra["template"], "managed")
    return entries


def build_plan(profile, answers, stack_commands):
    plan = []
    for relative, file_class in expand_sources(shipped_copy_list()):
        if relative.startswith("templates/"):
            continue
        plan.append({"target": relative, "source": relative, "template": False, "class": file_class})
    for target, (template, file_class) in render_entries(profile, answers).items():
        plan.append({"target": target, "source": template, "template": True, "class": file_class})
    # agent personas: markdown is canonical, codex needs TOML projection
    for fmt in profile["agent_formats"]:
        if fmt == "toml":
            for name in sorted(os.listdir(os.path.join(ROOT, ".agents", "agents"))):
                if not name.endswith(".md") or name.startswith("_"):
                    continue
                plan.append({
                    "target": ".codex/agents/" + name[:-3] + ".toml",
                    "source": ".agents/agents/" + name,
                    "template": False,
                    "class": "managed",
                    "convert": "md_to_toml_agent",
                })
    return plan


def md_to_toml_agent(text):
    """Convert a persona markdown file into the Codex custom-agent TOML shape."""
    name = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
    description = re.search(r"^description:\s*(.+)$", text, re.MULTILINE)
    body = re.sub(r"^---(.+?)---\s*", "", text, flags=re.DOTALL).strip()
    name_value = name.group(1).strip() if name else "agent"
    description_value = description.group(1).strip() if description else ""
    return (
        "name = " + json.dumps(name_value) + "\n"
        "description = " + json.dumps(description_value) + "\n"
        "developer_instructions = " + json.dumps(body) + "\n"
    )


def materialise(plan, target, values, dry_run=False, force=False, only_managed=False):
    manifest_path = os.path.join(target, ".harness", "manifest.json")
    first_run = not os.path.exists(manifest_path)
    previous = read_json(manifest_path, {}) or {}
    previous_files = previous.get("files", {})
    conflicts, written = [], []

    for entry in plan:
        destination = os.path.join(target, entry["target"])
        source = os.path.join(ROOT, entry["source"])
        if not os.path.exists(source):
            sys.exit("missing template source: " + entry["source"])
        renderable = entry.get("template") or entry["source"].endswith(
            (".tmpl", ".md", ".json", ".sh", ".py", ".yml", ".yaml", ".py", ".txt")
        )
        text = render_mod.read_template(source) if renderable else None
        if text is not None:
            try:
                text = render_mod.render(text, values)
            except render_mod.RenderError as error:
                sys.exit("render failed for " + entry["source"] + ": " + str(error))
        if entry.get("convert") == "md_to_toml_agent":
            text = md_to_toml_agent(render_mod.read_template(source))
        payload = text if text is not None else open(source, "rb").read()

        exists = os.path.exists(destination)
        recorded = previous_files.get(entry["target"])
        if exists and entry["class"] == "seed":
            continue
        if exists and entry["class"] == "user":
            continue
        if exists and not force and not first_run:
            current_hash = sha256_of(destination)
            if recorded and recorded.get("sha256") == current_hash:
                pass  # untouched managed file: re-render freely
            elif entry["class"] == "managed":
                conflicts.append(entry["target"])
                continue

        if dry_run:
            written.append(entry["target"])
            continue
        os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
        if isinstance(payload, bytes):
            with open(destination, "wb") as handle:
                handle.write(payload)
        else:
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write(payload)
        if payload is not None and destination.endswith((".sh", ".py")):
            os.chmod(destination, 0o755)
        written.append(entry["target"])

    if not dry_run:
        files = dict(previous_files)
        for entry in plan:
            destination = os.path.join(target, entry["target"])
            if not os.path.exists(destination):
                continue
            files[entry["target"]] = {
                "class": entry["class"],
                "sha256": sha256_of(destination),
                "template": entry["source"] if entry.get("template") else None,
            }
        manifest = {
            "template_version": "2.0.0",
            "provider": values["provider"],
            "answers": {"project": values["project"], "stack": values["stack_id"]},
            "files": files,
        }
        write_json(manifest_path, manifest)
        profile = provider_mod.load(values["provider"])
        skills_dir = os.path.join(ROOT, ".agents", "skills")
        required_skills = sorted(
            name for name in os.listdir(skills_dir)
            if os.path.isdir(os.path.join(skills_dir, name))
        )
        write_json(os.path.join(target, ".harness", "provider.json"), {
            "provider": profile["id"],
            "display_name": profile["display_name"],
            "skills_root": profile["skills_root"],
            "agents_root": profile["agents_root"],
            "docs": profile["docs"],
            "forbidden": profile["forbidden"],
            "limits": profile["limits"],
            "notes": profile["notes"],
            "required_skills": required_skills,
        })
    return written, conflicts


def scaffold(target, provider_id, name=None, stack_id=None, force=False, dry_run=False):
    profile = provider_mod.load(provider_id)
    stack_id = stack_id or detect_stack(target)
    stack, commands = load_stack(stack_id, target)
    name = name or os.path.basename(os.path.abspath(target))
    answers = answers_for(profile, stack, commands, name)
    values = dict(answers)
    values["agents_root"] = profile["agents_root"] or ".agents/agents"
    values["provider_docs"] = ",".join(profile["docs"])

    # config.json needs the commands as JSON, so render it separately from a dict
    plan = build_plan(profile, answers, commands)
    for entry in plan:
        if entry["target"] == ".harness/config.json":
            config = read_json(os.path.join(ROOT, "templates", "state", "config.json.tmpl"), None)
            if config is None:
                config = read_json(os.path.join(ROOT, "templates", "state", "config.json"), {})
            config["project"] = name
            config["commands"].update(commands)
            config["commands"]["verify"] = "./scripts/verify.sh"
            config["profile"] = config.get("profile", "full")
            config["provider"] = profile["id"]
            entry["override_text"] = json.dumps(config, indent=2) + "\n"

    if dry_run:
        return plan, [], True
    written, conflicts = materialise(plan, target, values, dry_run=False, force=force)
    return plan, conflicts, written


def cmd_init(args):
    target = os.path.abspath(args.target or ".")
    if os.path.exists(os.path.join(target, "AGENTS.md")) and not args.force:
        sys.exit("refusing to overwrite " + os.path.join(target, "AGENTS.md") + "; use --force")
    os.makedirs(target, exist_ok=True)
    plan, conflicts, written = scaffold(target, args.provider, args.name, args.stack, args.force)
    print("scaffolded " + str(len(written)) + " files for provider '" + args.provider + "' into " + target)
    if conflicts:
        print("kept existing files (not managed): " + ", ".join(conflicts))
    return 0


def cmd_self(args):
    repo = ROOT
    state = read_json(os.path.join(repo, ".harness", "provider.json"), {}) or {}
    provider_id = args.provider or state.get("provider") or "all"
    stack, commands = load_stack(args.stack or detect_stack(repo), repo)
    profile = provider_mod.load(provider_id)
    name = "harness-engineering"
    answers = answers_for(profile, stack, commands, name)
    values = dict(answers)
    values["agents_root"] = profile["agents_root"] or ".agents/agents"
    values["provider_docs"] = ",".join(profile["docs"])
    plan = [entry for entry in build_plan(profile, answers, commands) if entry.get("template")]
    if args.check:
        manifest = read_json(os.path.join(repo, ".harness", "manifest.json"), {}) or {}
        drift = []
        for entry in plan:
            if entry.get("class") != "managed":
                continue  # seeds and user files belong to the user; drift is not an error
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
    written, conflicts = materialise(plan, repo, values, force=args.force)
    print("regenerated " + str(len(written)) + " instance files")
    if conflicts:
        print("kept locally edited files: " + ", ".join(conflicts))
    return 0


def cmd_check(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        sys.exit("no .harness/manifest.json in " + target + "; run scaffold.sh init")
    profile = provider_mod.load(manifest.get("provider", "generic"))
    problems, markers = [], []

    for relative in profile["forbidden"]:
        candidate = os.path.join(target, relative)
        if os.path.exists(candidate):
            problems.append("forbidden for provider " + profile["id"] + ": " + relative)

    for required in ["AGENTS.md", ".agents/skills", ".agents/rules"]:
        if not os.path.exists(os.path.join(target, required)):
            problems.append("missing required path: " + required)

    for relative, record in manifest.get("files", {}).items():
        destination = os.path.join(target, relative)
        if not os.path.exists(destination):
            problems.append("manifest file missing: " + relative)
            continue
        if record.get("class") == "managed" and record.get("sha256") != sha256_of(destination):
            markers.append("locally modified managed file: " + relative)
        if record.get("class") in ("managed", "seed") and relative.endswith(".md"):
            text = open(destination, "r", encoding="utf-8", errors="replace").read()
            for marker in render_mod.unresolved_markers(text):
                markers.append(relative + ": " + marker)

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
        "provider": manifest.get("provider"),
        "template_version": manifest.get("template_version"),
        "answers": manifest.get("answers", {}),
        "files": len(manifest.get("files", {})),
    }
    print(json.dumps(payload) if args.json else
          "provider=" + str(payload["provider"]) + " version=" + str(payload["template_version"]) +
          " files=" + str(payload["files"]))
    return 0


def cmd_switch(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        sys.exit("no manifest; run scaffold.sh init first")
    removed = 0
    for relative in manifest.get("files", {}):
        destination = os.path.join(target, relative)
        if os.path.exists(destination):
            os.remove(destination)
            removed += 1
    for root_dir, dirnames, _filenames in os.walk(target, topdown=False):
        for name in dirnames:
            candidate = os.path.join(root_dir, name)
            if os.path.abspath(candidate) == os.path.abspath(target):
                continue
            try:
                if not os.listdir(candidate):
                    os.rmdir(candidate)
            except OSError:
                pass
    print("removed " + str(removed) + " generated files")
    plan, conflicts, written = scaffold(target, args.provider, manifest.get("answers", {}).get("project"),
                                        manifest.get("answers", {}).get("stack"), force=True)
    print("re-scaffolded for provider '" + args.provider + "': " + str(len(written)) + " files")
    return 0


def cmd_upgrade(args):
    target = os.path.abspath(args.target or ".")
    manifest = read_json(os.path.join(target, ".harness", "manifest.json"), None)
    if manifest is None:
        sys.exit("no manifest; run scaffold.sh init first")
    plan, conflicts, written = scaffold(target, manifest.get("provider"), manifest.get("answers", {}).get("project"),
                                        manifest.get("answers", {}).get("stack"), force=args.force)
    print("upgraded " + str(len(written)) + " files (template " + "2.0.0" + ")")
    if conflicts:
        print("skipped locally edited files (use --force to overwrite): " + ", ".join(conflicts))
    return 0


def cmd_list(_args):
    for provider_id in provider_mod.available():
        profile = provider_mod.load(provider_id)
        print(provider_id.ljust(9) + profile["display_name"])
    return 0


def main():
    parser = argparse.ArgumentParser(prog="scaffold.sh", description="Provider-aware harness scaffolder")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--provider", required=True)
    init.add_argument("--target", default=".")
    init.add_argument("--name")
    init.add_argument("--stack")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    switch = sub.add_parser("switch")
    switch.add_argument("--provider", required=True)
    switch.add_argument("--target", default=".")
    switch.set_defaults(func=cmd_switch)

    upgrade = sub.add_parser("upgrade")
    upgrade.add_argument("--target", default=".")
    upgrade.add_argument("--force", action="store_true")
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
    self_cmd.add_argument("--provider")
    self_cmd.add_argument("--stack")
    self_cmd.add_argument("--force", action="store_true")
    self_cmd.set_defaults(func=cmd_self)

    listing = sub.add_parser("list-providers")
    listing.set_defaults(func=cmd_list)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())