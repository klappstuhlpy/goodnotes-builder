#!/usr/bin/env python3
"""bump_version.py <major|minor|patch|X.Y.Z> [--tag]
Single source: VERSION. Updates plugin.json, marketplace.json, README.md, SKILL.md (Zeile 'Version:'), moves [Unreleased] in CHANGELOG.md to the new release
and fixes the compare links. Run it for every release; then commit (and optionally tag)."""
import datetime, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
PLUGIN = P("plugins", "goodnotes-builder", ".claude-plugin", "plugin.json")
README = P("README.md")
MARKET = P(".claude-plugin", "marketplace.json")
SKILL = P("plugins", "goodnotes-builder", "skills", "goodnotes-builder", "SKILL.md")
REPO = "https://github.com/klappstuhlpy/goodnotes-builder"

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    cur = open(P("VERSION")).read().strip(); a = sys.argv[1]
    ma, mi, pa = map(int, cur.split("."))
    new = {"major": "%d.0.0" % (ma + 1), "minor": "%d.%d.0" % (ma, mi + 1), "patch": "%d.%d.%d" % (ma, mi, pa + 1)}.get(a, a)
    if not re.fullmatch(r"\d+\.\d+\.\d+", new): sys.exit("ungültige Version: " + new)
    open(P("VERSION"), "w").write(new + "\n"); open(os.path.join(os.path.dirname(SKILL), "VERSION"), "w").write(new + "\n")  # copy inside the plugin (installed copies have no repo root)
    d = json.load(open(PLUGIN)); d["version"] = new; json.dump(d, open(PLUGIN, "w"), indent=2, ensure_ascii=False); open(PLUGIN, "a").write("\n")
    r = open(README, encoding="utf-8").read(); open(README, "w", encoding="utf-8").write(re.sub(r"^Version \d+\.\d+\.\d+", "Version " + new, r, flags=re.M))
    m = json.load(open(MARKET, encoding="utf-8")); m.setdefault("metadata", {})["version"] = new; json.dump(m, open(MARKET, "w", encoding="utf-8"), indent=2, ensure_ascii=False); open(MARKET, "a").write("\n")
    s = open(SKILL, encoding="utf-8").read()
    s = re.sub(r"^Version: .*$", "Version: " + new, s, flags=re.M) if re.search(r"^Version: ", s, re.M) else s.replace("\n# goodnotes-builder", "\n# goodnotes-builder\nVersion: " + new, 1)
    open(SKILL, "w", encoding="utf-8").write(s)
    c = open(P("CHANGELOG.md"), encoding="utf-8").read(); today = datetime.date.today().isoformat()
    c = c.replace("## [Unreleased]\n", "## [Unreleased]\n\n## [%s] - %s\n" % (new, today), 1)
    c = re.sub(r"^\[Unreleased\]: .*$", "[Unreleased]: %s/compare/v%s...HEAD" % (REPO, new), c, flags=re.M)
    c = re.sub(r"^(\[%s\]: .*)$" % re.escape(cur), "[%s]: %s/compare/v%s...v%s\n\\1" % (new, REPO, cur, new), c, flags=re.M)
    open(P("CHANGELOG.md"), "w", encoding="utf-8").write(c)
    print("%s -> %s" % (cur, new))
    if "--tag" in sys.argv: subprocess.run(["git", "-C", ROOT, "tag", "v" + new], check=True)
main()
