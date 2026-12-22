#!/usr/bin/env python3
"""pwf-compact: move closed sections of the planning-with-files files into plan_ref/.

Subcommands (run with python3, from the project root):
  check   [--limit-kb N]          sizes of the three pwf files; exit 3 if one is over the limit
  list    <pwf-file>              the ##/### headings of a pwf file, numbered, with sizes
  archive <pwf-file> <match>...   move each matching section, verbatim, to plan_ref/, with an id
  verify                          every [Xnn] id cited in the pwf files exists in plan_ref/
  show    <id>...                 print archived sections by id (P07, F31, S37), with their children
  note    <id> <text>             add a dated, marked note line under an archived heading (e.g.
                                  "superseded by S37"); the section's own text is never changed

A section is a `##` or `###` heading and every line up to the next heading of the same or a
higher level (so a `##` takes its `###` children with it). Headings inside ``` fences are ignored.
<match> is a substring of the heading text; it must match exactly one section, or nothing moves.
Every heading inside a moved block gets the next free id: P.. (task_plan), F.. (findings),
S.. (progress). Ids are never reused; the plan_ref index is rebuilt after each move.

Plan directory: --dir, else $PWF_PLAN_ROOT, else .planning/$PLAN_ID, else .planning/.active_plan,
else the newest .planning/<dir>, else the current directory (legacy layout). plan_ref/ sits next to
task_plan.md. In a git work tree, /plan_ref/ (or the plan dir's plan_ref/) is added to .gitignore.
"""
import argparse
import os
import re
import subprocess
import sys

KINDS = {
    "task_plan.md": ("P", "plan.md"),
    "findings.md": ("F", "findings.md"),
    "progress.md": ("S", "progress.md"),
}
DEFAULT_LIMIT_KB = int(os.environ.get("PWF_COMPACT_LIMIT_KB", "30"))
HEADING = re.compile(r"^(#{2,3}) (.*)$")
ID_IN_HEADING = re.compile(r"^(#{2,3}) \[([PFS])(\d+)\] ")
SEPARATOR = "\n---\n"


def plan_dir(explicit):
    if explicit:
        return os.path.abspath(explicit)
    root = os.environ.get("PWF_PLAN_ROOT") or os.getcwd()
    planning = os.path.join(root, ".planning")
    plan_id = os.environ.get("PLAN_ID")
    if plan_id and os.path.isdir(os.path.join(planning, plan_id)):
        return os.path.join(planning, plan_id)
    active = os.path.join(planning, ".active_plan")
    if os.path.isfile(active):
        name = open(active).read().strip()
        if name and os.path.isdir(os.path.join(planning, name)):
            return os.path.join(planning, name)
    if os.path.isdir(planning):
        dirs = [os.path.join(planning, d) for d in os.listdir(planning)
                if not d.startswith(".") and os.path.isfile(os.path.join(planning, d, "task_plan.md"))]
        if dirs:
            return max(dirs, key=os.path.getmtime)
    return root


def headings(lines):
    """(index, level, text) of every ##/### heading outside code fences."""
    out, fenced = [], False
    for i, line in enumerate(lines):
        if line.startswith("```"):
            fenced = not fenced
            continue
        m = HEADING.match(line)
        if m and not fenced:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def section_end(lines, heads, k):
    _, level, _ = heads[k]
    for j in range(k + 1, len(heads)):
        if heads[j][1] <= level:
            return heads[j][0]
    return len(lines)


def read_archive(path, name):
    """(body text, max id number) of an existing plan_ref file, or ('', 0)."""
    if not os.path.isfile(path):
        return "", 0
    text = open(path).read()
    cut = text.find(SEPARATOR)
    body = text[cut + len(SEPARATOR):] if cut >= 0 else text
    body = body.lstrip("\n")
    nums = [int(m.group(3)) for m in map(ID_IN_HEADING.match, body.split("\n")) if m]
    return body, max(nums, default=0)


def write_archive(path, name, prefix, body):
    rows = []
    for line in body.split("\n"):
        m = re.match(r"^(#{2,3}) \[(" + prefix + r"\d+)\] (.*)$", line)
        if m:
            indent = "" if m.group(1) == "##" else "↳ "
            rows.append(f"| {m.group(2)} | {indent}{m.group(3).replace('|', chr(92) + '|')} |")
    head = [
        f"# plan_ref/{os.path.basename(path)}: closed sections of `{name}`",
        "",
        f"Sections moved here verbatim by pwf-compact, each heading tagged `[{prefix}NN]`. Never edit a",
        f"section; ids are never reused. Find one: `grep -n '\\[{prefix}NN\\]' plan_ref/{os.path.basename(path)}`.",
        "History only: \"next\", \"open\" or \"uncommitted\" in a section describes the day it was written.",
        "",
        "## Index",
        "",
        "| id | section |",
        "|---|---|",
        *rows,
        "",
        "---",
        "",
    ]
    with open(path, "w") as f:
        f.write("\n".join(head) + body)


def ensure_gitignored(pdir):
    try:
        top = subprocess.run(["git", "-C", pdir, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return
    target = os.path.join(pdir, "plan_ref")
    if subprocess.run(["git", "-C", top, "check-ignore", "-q", target + "/x"]).returncode == 0:
        return
    rel = "/" + os.path.relpath(target, top) + "/"
    gi = os.path.join(top, ".gitignore")
    existing = open(gi).read() if os.path.exists(gi) else ""
    sep = "" if not existing else ("\n" if existing.endswith("\n") else "\n\n")
    with open(gi, "a") as f:
        f.write(f"{sep}### planning-with-files archive (pwf-compact) ###\n{rel}\n")
    print(f"added {rel} to .gitignore")


def cmd_check(args):
    pdir = plan_dir(args.dir)
    over = []
    for name in KINDS:
        p = os.path.join(pdir, name)
        if os.path.isfile(p):
            kb = os.path.getsize(p) / 1024
            flag = "  OVER" if kb > args.limit_kb else ""
            print(f"{name:14} {kb:7.1f} kB{flag}")
            if flag:
                over.append(name)
    print(f"limit {args.limit_kb} kB per file (PWF_COMPACT_LIMIT_KB); plan dir {pdir}")
    return 3 if over else 0


def cmd_list(args):
    pdir = plan_dir(args.dir)
    lines = open(os.path.join(pdir, args.file)).read().split("\n")
    heads = headings(lines)
    for k, (i, level, text) in enumerate(heads):
        size = sum(len(l) + 1 for l in lines[i:section_end(lines, heads, k)])
        print(f"{i + 1:5}  {'  ' if level == 3 else ''}{text[:100]}  ({size / 1024:.1f} kB)")
    return 0


def cmd_archive(args):
    if args.file not in KINDS:
        sys.exit(f"pwf-compact: {args.file} is not one of {', '.join(KINDS)}")
    pdir = plan_dir(args.dir)
    src = os.path.join(pdir, args.file)
    original = open(src).read()
    lines = original.split("\n")
    heads = headings(lines)

    spans = []
    for match in args.match:
        hits = [k for k, (_, _, t) in enumerate(heads) if match in t]
        if len(hits) != 1:
            names = "; ".join(heads[k][2][:80] for k in hits) or "none"
            sys.exit(f"pwf-compact: '{match}' matches {len(hits)} sections ({names}). Nothing moved.")
        k = hits[0]
        if ID_IN_HEADING.match(lines[heads[k][0]]):
            sys.exit(f"pwf-compact: '{heads[k][2]}' already carries an id. Nothing moved.")
        spans.append((heads[k][0], section_end(lines, heads, k)))
    spans.sort()
    for (a0, a1), (b0, _) in zip(spans, spans[1:]):
        if b0 < a1:
            sys.exit("pwf-compact: two matches overlap (one section holds the other). Nothing moved.")

    prefix, ref_name = KINDS[args.file]
    ref_dir = os.path.join(pdir, "plan_ref")
    os.makedirs(ref_dir, exist_ok=True)
    ref = os.path.join(ref_dir, ref_name)
    body, last = read_archive(ref, args.file)

    moved, assigned = [], []
    for a, b in spans:
        block = lines[a:b]
        while block and block[-1] == "":
            block.pop()
        fenced = False
        for j, line in enumerate(block):
            if line.startswith("```"):
                fenced = not fenced
                continue
            m = HEADING.match(line)
            if m and not fenced:
                last += 1
                tag = f"{prefix}{last:02d}"
                block[j] = f"{m.group(1)} [{tag}] {m.group(2)}"
                assigned.append((tag, m.group(2)))
        moved.append("\n".join(block))

    kept = []
    prev = 0
    for a, b in spans:
        kept.extend(lines[prev:a])
        prev = b
    kept.extend(lines[prev:])
    new_src = re.sub(r"\n{3,}", "\n\n", "\n".join(kept))

    # Verbatim check: stripping the new tags from the moved blocks gives back the cut lines.
    strip = re.compile(r"^(#{2,3}) \[" + prefix + r"\d+\] ", re.M)
    for (a, b), block in zip(spans, moved):
        if strip.sub(r"\1 ", block) != "\n".join(lines[a:b]).rstrip("\n"):
            sys.exit("pwf-compact: verbatim check failed. Nothing written.")

    if body and not body.endswith("\n"):
        body += "\n"
    body += ("\n" if body else "") + "\n\n".join(moved) + "\n"
    write_archive(ref, args.file, prefix, body)
    with open(src, "w") as f:
        f.write(new_src)
    ensure_gitignored(pdir)
    for tag, text in assigned:
        print(f"{tag}  {text[:110]}")
    print(f"{args.file}: {len(original) / 1024:.1f} kB -> {len(new_src) / 1024:.1f} kB; "
          f"moved to plan_ref/{ref_name}")
    return 0


def cmd_verify(args):
    pdir = plan_dir(args.dir)
    known = set()
    for _, ref_name in KINDS.values():
        p = os.path.join(pdir, "plan_ref", ref_name)
        if os.path.isfile(p):
            for line in open(p):
                m = ID_IN_HEADING.match(line)
                if m:
                    known.add(m.group(2) + m.group(3))
    missing = []
    cite = re.compile(r"\b([PFS])(\d{2,})\b")
    for name in KINDS:
        p = os.path.join(pdir, name)
        if not os.path.isfile(p):
            continue
        for n, line in enumerate(open(p), 1):
            for m in cite.finditer(line):
                tag = m.group(1) + m.group(2)
                if tag not in known:
                    missing.append(f"{name}:{n}: {tag}")
    for line in missing:
        print("unknown id", line)
    print(f"{len(known)} ids in plan_ref; {len(missing)} unknown citations")
    return 1 if missing else 0


def ref_path(pdir, tag):
    prefix = tag[:1].upper()
    for _, (pre, ref_name) in KINDS.items():
        if pre == prefix:
            return os.path.join(pdir, "plan_ref", ref_name)
    sys.exit(f"pwf-compact: '{tag}' does not start with P, F or S")


def find_section(lines, tag):
    """(start, end) of the archived section tagged [tag], or None."""
    want = f"[{tag.upper()}]"
    heads = headings(lines)
    for k, (i, _, text) in enumerate(heads):
        if text.startswith(want + " "):
            return i, section_end(lines, heads, k)
    return None


def cmd_show(args):
    pdir = plan_dir(args.dir)
    status = 0
    for tag in args.ids:
        path = ref_path(pdir, tag)
        lines = open(path).read().split("\n") if os.path.isfile(path) else []
        span = find_section(lines, tag)
        if not span:
            print(f"pwf-compact: no section [{tag.upper()}] in plan_ref/{os.path.basename(path)}")
            status = 1
            continue
        print(f"--- plan_ref/{os.path.basename(path)}, lines {span[0] + 1}-{span[1]}")
        print("\n".join(lines[span[0]:span[1]]).rstrip("\n"))
    return status


def cmd_note(args):
    import datetime
    pdir = plan_dir(args.dir)
    path = ref_path(pdir, args.id)
    lines = open(path).read().split("\n") if os.path.isfile(path) else []
    span = find_section(lines, args.id)
    if not span:
        sys.exit(f"pwf-compact: no section [{args.id.upper()}] in plan_ref/{os.path.basename(path)}")
    i = span[0] + 1
    while i < len(lines) and lines[i].startswith("> **pwf-compact note"):
        i += 1
    lines.insert(i, f"> **pwf-compact note ({datetime.date.today().isoformat()}):** {args.text}")
    with open(path, "w") as f:
        f.write("\n".join(lines))
    print(f"noted under [{args.id.upper()}] in plan_ref/{os.path.basename(path)}")
    return 0


def main():
    ap = argparse.ArgumentParser(prog="pwf_compact.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", help="plan directory (default: resolved like planning-with-files)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--limit-kb", type=int, default=DEFAULT_LIMIT_KB)
    lst = sub.add_parser("list")
    lst.add_argument("file", choices=list(KINDS))
    a = sub.add_parser("archive")
    a.add_argument("file", choices=list(KINDS))
    a.add_argument("match", nargs="+")
    sub.add_parser("verify")
    sh = sub.add_parser("show")
    sh.add_argument("ids", nargs="+")
    no = sub.add_parser("note")
    no.add_argument("id")
    no.add_argument("text")
    args = ap.parse_args()
    return {"check": cmd_check, "list": cmd_list, "archive": cmd_archive, "verify": cmd_verify,
            "show": cmd_show, "note": cmd_note}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
