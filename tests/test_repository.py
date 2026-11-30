"""The repository as it is published: versions, links, install pins, the CI workflow, and what a file may contain."""
import ast
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from conftest import ROOT, SCRIPTS, SKILL

SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
WORKFLOW = ROOT / ".github" / "workflows" / "tests.yml"
REQUIREMENTS = SKILL / "requirements.txt"
HEADLESS = SKILL / "requirements-headless.txt"
PINNED_PYTHONS = ("3.10", "3.11", "3.12", "3.13", "3.14")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def tracked_files():
    """What git tracks, as it would be committed; in a copy without git, every file but caches."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout.decode()
        if out:
            return [p for p in out.split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        pass
    skip = {".git", "__pycache__", ".pytest_cache"}
    return [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and not skip & set(p.relative_to(ROOT).parts)]


def repository_files():
    return [ROOT / f for f in tracked_files() if (ROOT / f).is_file()]


def fail_masked(rule, places):
    """A failure that names no place: CI logs are public, and a file's name can be the leak. REFINISH_SHOW_PLACES=1 in
    your own terminal names them."""
    if places:
        names = places if os.environ.get("REFINISH_SHOW_PLACES") else [
            hashlib.sha256(str(p).encode()).hexdigest()[:10] for p in places]
        pytest.fail(f"{rule}: " + ", ".join(map(str, names)), pytrace=False)


def frontmatter(skill):
    yaml = pytest.importorskip("yaml")
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    return yaml.safe_load(re.match(r"^---\n(.*?)\n---\n", text, re.S).group(1))


# ----------------------------------------------------------------------------------------------------------- versions

def test_every_version_agrees():
    """The two manifests, both skills and the newest release in the changelog name one version."""
    claude, codex = load(ROOT / ".claude-plugin" / "plugin.json"), load(ROOT / ".codex-plugin" / "plugin.json")
    versions = {claude["version"], codex["version"], *(frontmatter(s)["metadata"]["version"] for s in SKILLS)}
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    versions.add(re.search(r"^## \[(\d+\.\d+\.\d+)\]", log, re.M).group(1))
    assert len(versions) == 1, versions


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_skill_frontmatter(skill):
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    front = frontmatter(skill)                          # (a strict parser, as the agents' skill loaders use)
    assert front["name"] == skill.name and re.fullmatch(r"[a-z0-9-]{1,64}", front["name"])
    assert 0 < len(front["description"]) <= 1024
    assert "<" not in front["description"] and ">" not in front["description"]
    assert len(front.get("compatibility", "")) <= 500
    assert all(isinstance(v, str) for v in front.get("metadata", {}).values())
    assert len(text.splitlines()) < 500


def test_both_hosts_find_the_same_plugin_and_skills():
    claude, codex = load(ROOT / ".claude-plugin" / "plugin.json"), load(ROOT / ".codex-plugin" / "plugin.json")
    for key in ("name", "version", "description", "author", "homepage", "repository", "license", "keywords"):
        assert codex[key] == claude[key], key
    listed = {(ROOT / rel).resolve() for rel in claude["skills"]}
    found = {p.parent.resolve() for p in (ROOT / codex["skills"]).glob("*/SKILL.md")}
    assert listed == found == {s.resolve() for s in SKILLS} and len(found) == 2
    markets = load(ROOT / ".claude-plugin" / "marketplace.json"), load(ROOT / ".agents" / "plugins" / "marketplace.json")
    assert all(m["name"] == claude["name"] and [p["name"] for p in m["plugins"]] == [claude["name"]] for m in markets)
    sources = markets[0]["plugins"][0]["source"], markets[1]["plugins"][0]["source"]["path"]
    assert all((ROOT / s / ".claude-plugin" / "plugin.json").is_file() for s in sources)


def icon_size(path):
    """(width, height) of a raster icon or an SVG's viewBox."""
    if path.suffix == ".svg":
        w, h = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', path.read_text(encoding="utf-8")).groups()
        return float(w), float(h)
    cv2 = pytest.importorskip("cv2")
    h, w = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).shape[:2]
    return w, h


def test_listings():
    """What the two directories ask of a listing: its limits, square icons, and 512 to 2048 px under 2 MB for Claude's."""
    claude, codex = load(ROOT / ".claude-plugin" / "plugin.json"), load(ROOT / ".codex-plugin" / "plugin.json")
    ui = codex["interface"]
    assert len(ui["displayName"]) <= 30 and len(ui["shortDescription"]) <= 30 and len(ui["longDescription"]) <= 4000
    assert len(ui["defaultPrompt"]) <= 3 and all(len(p) <= 128 for p in ui["defaultPrompt"])
    assert re.fullmatch(r"#[0-9A-Fa-f]{6}", ui["brandColor"])
    for rel in (claude["icon"], ui["composerIcon"], ui["logo"]):
        w, h = icon_size(ROOT / rel)
        assert w == h >= 48, rel
    assert 512 <= icon_size(ROOT / claude["icon"])[0] <= 2048 and (ROOT / claude["icon"]).stat().st_size < 2_000_000
    assert all((ROOT / rel).is_file() for rel in ui.get("screenshots", []))


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_a_skill_travels_with_its_icons_and_licence(skill):
    """A skill is often copied on its own, without the repository round it."""
    yaml = pytest.importorskip("yaml")
    ui = yaml.safe_load((skill / "agents" / "openai.yaml").read_text(encoding="utf-8"))["interface"]
    for key, brand in (("icon_small", "icon-small.svg"), ("icon_large", "icon-512.png")):
        assert (skill / ui[key]).read_bytes() == (ROOT / "assets" / "brand" / brand).read_bytes(), key
    assert (skill / "LICENSE").read_text(encoding="utf-8") == (ROOT / "LICENSE").read_text(encoding="utf-8")


# -------------------------------------------------------------------------------------------------------------- links

def markdown_files():
    return [p for p in repository_files() if p.suffix == ".md"]


def test_markdown_links_resolve():
    """Markdown links and the HTML images and links in the READMEs' headers point at files that exist."""
    bad = []
    for md in markdown_files():
        text = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\]\(([^)#\s]+)", text) + re.findall(r"(?:src|srcset|href)=\"([^\"#]+)\"", text):
            if not re.match(r"[a-z]+:", target) and not (md.parent / target).exists():
                bad.append(f"{md.relative_to(ROOT)} -> {target}")
    fail_masked("broken-link", bad)


def heading_anchor(heading):
    """GitHub's anchor for a heading: inline code kept as text, tags and link markup dropped, lower case, punctuation
    other than hyphens and underscores removed, spaces to hyphens."""
    parts = re.split(r"(`[^`]+`)", heading.strip())
    text = "".join(p[1:-1] if p.startswith("`") else re.sub(r"</?[A-Za-z][A-Za-z0-9-]*(\s[^<>]*)?/?>", "", p)
                   for p in parts)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path):
    seen, found, code = {}, set(), False
    for line in path.read_text(encoding="utf-8").splitlines():
        code = code ^ line.startswith("```")
        if not code and re.match(r"#{1,6} ", line):
            a = heading_anchor(line.lstrip("#"))
            found.add(a if a not in seen else f"{a}-{seen[a]}")
            seen[a] = seen.get(a, 0) + 1
    return found


def test_markdown_section_links_resolve():
    bad = []
    for md in markdown_files():
        for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)\s]+)\)", md.read_text(encoding="utf-8")):
            dest = md.parent / target if target else md
            if not re.match(r"[a-z]+:", target) and dest.suffix == ".md" and dest.is_file() and anchor not in anchors(dest):
                bad.append(f"{md.relative_to(ROOT)} -> {target}#{anchor}")
    fail_masked("broken-link", bad)


def test_readmes_offer_every_language():
    readmes = sorted(p.name for p in ROOT.glob("README*.md"))
    assert len(readmes) == 5
    for name in readmes:
        text = (ROOT / name).read_text(encoding="utf-8")
        assert all(other in text for other in readmes if other != name), name


# ------------------------------------------------------------------------------------------------------ what files hold

PERSONAL = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?![\\/])\w"                       # a drive's folder
    r"|[\\/](?:Users|home)[\\/][\w.-]+"                                  # an account's folder
    r"|\b(?!git@)[\w.+-]+@(?!users\.noreply\.github\.com|example\.)[\w-]+(?:\.[\w-]+)+\b"     # an address
    r"|\b(?:sk-[\w-]{20,}|gh[pousr]_\w{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[\w-]{10,})"                  # a key
    r"|-----BEGIN [A-Z ]*PRIVATE KEY")


@pytest.mark.parametrize("sample", [
    "C" + ":/Us" + "ers/someone/pic.png", "/ho" + "me/someone/pic", "someone" + "@" + "mail" + ".org", "sk-" + "a1B2" * 6,
    "gh" + "p_" + "a1B2c3D4" * 3, "-----BEGIN RSA " + "PRIVATE KEY"])
def test_personal_data_rules_find_their_samples(sample):
    assert PERSONAL.search(f"text {sample} text")


@pytest.mark.parametrize("text", ["see https://example.com/a", "1+me" + "@users.noreply" + ".github.com", "git" + "@github.com:owner/repo",
                                  "https://files.example.org/x", "a 16:9 picture"])
def test_ordinary_text_is_not_personal(text):
    assert not PERSONAL.search(text)


def test_no_personal_data():
    """No path on someone's machine, address or key in a text file. A failure names no file and prints no text."""
    hits = []
    for p in repository_files():
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp") or p.parent.name == "tests":
            continue                                    # (the tests hold samples of what this looks for)
        if PERSONAL.search(p.read_text(encoding="utf-8", errors="replace")):
            hits.append(p.relative_to(ROOT))
    fail_masked("personal-data", hits)


def test_no_hidden_characters():
    """No text file holds a character that does not show: bidirectional controls, zero-width characters, a byte order
    mark, other format or control characters. A viewer may reorder the text round them (Trojan Source, CVE-2021-42574)."""
    hits = []
    for p in repository_files():
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            bad = sorted({f"U+{ord(c):04X}" for c in line.removesuffix("\r")
                          if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Co", "Cs") and c != "\t"})
            if bad:
                hits.append(f"{p.relative_to(ROOT)}:{i}")
    fail_masked("hidden-character", hits[:40])


def test_files_fit_the_plugin_directory():
    """The repository root is the plugin folder: every file under 5 MiB, and nothing binary but images."""
    files = repository_files()
    fail_masked("file-too-large", [p.relative_to(ROOT) for p in files if p.stat().st_size >= 5 * 2 ** 20])
    fail_masked("binary-file", [p.relative_to(ROOT) for p in files if p.suffix.lower() not in (
        ".png", ".jpg", ".jpeg", ".gif", ".webp") and b"\0" in p.read_bytes()])


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_a_skill_ships_only_what_it_should(skill):
    """What an installed skill holds: its documents, scripts, style numbers, drawn eval pictures and icons."""
    allowed = {".md", ".py", ".json", ".yaml", ".txt", ".png", ".svg", ".sh", ""}
    shipped = [ROOT / f for f in tracked_files() if skill in (ROOT / f).parents]
    fail_masked("unexpected-file", [p.relative_to(ROOT) for p in shipped if p.suffix.lower() not in allowed or (
        not p.suffix and p.name != "LICENSE")])


# ------------------------------------------------------------------------------------------------------- install pins

def entries(path):
    """A requirements file as (package, version, marker, hashes), its continued lines joined."""
    rows, current = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        current.append(line.rstrip("\\").strip())
        if not line.endswith("\\"):
            spec, _, rest = current[0].partition(";")
            name, version = spec.strip().split("==")
            hashes = [c.removeprefix("--hash=sha256:") for c in current[1:]]
            rows.append((name, version, rest.strip(), hashes))
            current = []
    assert not current, path
    return rows


def pins(path=None):
    rows = {}
    for name, version, marker, _ in entries(path or REQUIREMENTS):
        rows.setdefault(name, []).append((version, marker))
    return rows


def applies(marker, python):
    if not marker:
        return True
    op, value = re.fullmatch(r'python_version\s*(<|==|>=)\s*"(\d+\.\d+)"', marker).groups()
    a, b = (tuple(map(int, v.split("."))) for v in (python, value))
    return {"<": a < b, "==": a == b, ">=": a >= b}[op]


@pytest.mark.parametrize("path,opencv", [(REQUIREMENTS, "opencv-python"), (HEADLESS, "opencv-python-headless")],
                         ids=["desktop", "headless"])
@pytest.mark.parametrize("python", PINNED_PYTHONS)
def test_requirements_pin_each_package_once_per_python(path, opencv, python):
    rows = pins(path)
    assert set(rows) == {"numpy", "scipy", opencv}
    assert all(sum(applies(m, python) for _, m in rows[name]) == 1 for name in rows)


@pytest.mark.parametrize("path", [REQUIREMENTS, HEADLESS], ids=["desktop", "headless"])
def test_requirements_pin_every_wheel_by_hash(path):
    """Hash-checking mode: pip installs a package only as PyPI published it."""
    for name, version, _, hashes in entries(path):
        assert re.fullmatch(r"\d+(\.\d+)+", version), name
        assert len(hashes) >= 5 and len(set(hashes)) == len(hashes), (name, version)
        assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes), (name, version)


def test_both_requirements_differ_only_in_the_opencv_package():
    a, b = entries(REQUIREMENTS), entries(HEADLESS)
    assert [r for r in a if r[0] in ("numpy", "scipy")] == [r for r in b if r[0] in ("numpy", "scipy")]
    assert pins(REQUIREMENTS)["opencv-python"] == pins(HEADLESS)["opencv-python-headless"]


def test_pins_are_inside_the_tested_range():
    import check_env
    for name, key in (("numpy", "numpy"), ("scipy", "scipy"), ("opencv-python", "cv2")):
        assert all(check_env.in_range(key, v) for v, _ in pins()[name]), name


def test_ci_covers_both_ends_of_the_tested_range():
    """What check_env.py calls tested is what CI runs: the oldest versions, and the last release before the limit."""
    import check_env
    oldest = {n: v for n, v, _, _ in entries(ROOT / "tests" / "requirements-oldest.txt")}
    newest = {n: v for n, v, _, _ in entries(ROOT / "tests" / "requirements-newest.txt")}
    for name, key in (("numpy", "numpy"), ("scipy", "scipy"), ("opencv-python-headless", "cv2")):
        low, high = check_env.TESTED[key]
        assert check_env.version_tuple(oldest[name]) == low, name
        assert check_env.version_tuple(newest[name]) == (high[0], high[1] - 1), name


@pytest.mark.parametrize("name", ["requirements-oldest.txt", "requirements-newest.txt"])
def test_the_range_files_are_pinned_by_hash(name):
    rows = entries(ROOT / "tests" / name)
    assert {r[0] for r in rows} == {"numpy", "scipy", "opencv-python-headless"}
    assert all(len(r[3]) >= 5 and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in r[3]) for r in rows)


def test_requirements_are_the_only_install_route():
    """No script carries its own unpinned dependency list for `uv run` to resolve."""
    for p in SCRIPTS.glob("*.py"):
        head = re.search(r"^# dependencies = (\[.*\])$", p.read_text(encoding="utf-8"), re.M)
        assert not head or json.loads(head.group(1)) == [], p.name


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_step_zero_uses_the_environment_check(skill):
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert "check_env.py" in text and "pip install numpy" not in text


# --------------------------------------------------------------------------------------------------- the environment

def fake_env(monkeypatch, versions, errors=None, dists=None, managed=False, venv_ok=True):
    import check_env
    monkeypatch.setattr(check_env, "try_imports", lambda: (dict(versions), dict(errors or {})))
    monkeypatch.setattr(check_env, "installed_opencv", lambda: dict(dists or {}))
    monkeypatch.setattr(check_env, "externally_managed", lambda: managed)
    monkeypatch.setattr(check_env, "can_make_venv", lambda: venv_ok)
    return check_env


GOOD = {"numpy": "2.5.5", "scipy": "1.18.1", "cv2": "5.0.0"}
GONE = {n: "ModuleNotFoundError: no" for n in GOOD}


def test_env_ok(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, GOOD, dists={"opencv-python": "5.0.0.93"})
    out, code = env.report(tmp_path / "v")
    assert code == 0 and out["status"] == "ok" and "argv" not in out


def test_env_nothing_installed_gets_its_own_environment(monkeypatch, tmp_path):
    """An empty Python may still be another project's: nothing is installed into it unless asked."""
    env = fake_env(monkeypatch, {}, GONE)
    out, code = env.report(tmp_path / "v")
    assert code == 2 and out["status"] == "install" and len(out["argv"]) == 2
    assert out["argv"][0][1:] == ["-m", "venv", "--prompt", "refinish", str(tmp_path / "v")]
    assert out["use_python"].startswith(str(tmp_path / "v"))
    assert "--require-hashes" in out["argv"][1] and ":all:" in out["argv"][1]
    assert any(a.endswith("requirements.txt") or a.endswith("requirements-headless.txt") for a in out["argv"][1])


def test_env_here_installs_into_this_python_only_when_asked(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    out, _ = env.report(tmp_path / "v", here=True)
    assert len(out["argv"]) == 1 and out["use_python"] == sys.executable


def test_env_here_refuses_a_system_managed_python(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE, managed=True)
    out, code = env.report(tmp_path / "v", here=True)
    assert code == 2 and out["status"] == "blocked" and "argv" not in out


def test_env_honours_the_folder_it_is_given(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    assert str(tmp_path / "elsewhere") in env.report(tmp_path / "elsewhere")[0]["argv"][0]


def test_env_some_installed_gets_its_own_environment(monkeypatch, tmp_path):
    """Pins applied over an existing numpy would change it under the user's other projects."""
    env = fake_env(monkeypatch, {"numpy": "2.3.1"}, {k: v for k, v in GONE.items() if k != "numpy"})
    out, code = env.report(tmp_path / "v")
    assert code == 2 and len(out["argv"]) == 2 and out["argv"][0][1:3] == ["-m", "venv"]
    assert out["use_python"].startswith(str(tmp_path))


def test_env_two_opencv_packages_get_their_own_environment(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, GOOD, dists={"opencv-python": "5.0.0.93", "opencv-python-headless": "5.0.0.93"})
    out, code = env.report(tmp_path / "v", here=True)
    assert code == 2 and out["status"] == "install" and out["argv"][0][1:3] == ["-m", "venv"]
    assert str(env.REQUIREMENTS[True]) in out["argv"][-1]


def test_env_outside_the_tested_range_still_runs(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {**GOOD, "cv2": "4.8.1"}, dists={"opencv-python": "4.8.1.78"})
    out, code = env.report(tmp_path / "v")
    assert code == 1 and out["status"] == "untested" and out["outside_tested_range"] == ["cv2"]


@pytest.mark.parametrize("name,version", [("numpy", "2.1.0"), ("numpy", "2.6.0"), ("scipy", "1.19.0"), ("cv2", "5.2.0")])
def test_env_calls_untested_what_ci_does_not_run(monkeypatch, tmp_path, name, version):
    env = fake_env(monkeypatch, {**GOOD, name: version}, dists={"opencv-python": "5.0.0.93"})
    assert env.report(tmp_path / "v")[0]["outside_tested_range"] == [name]


def test_env_broken_desktop_opencv_suggests_headless(monkeypatch, tmp_path):
    errors = {"cv2": "ImportError: libGL.so.1: cannot open shared object file"}
    env = fake_env(monkeypatch, {k: v for k, v in GOOD.items() if k != "cv2"}, errors, dists={"opencv-python": "5.0.0.93"})
    assert str(env.REQUIREMENTS[True]) in env.report(tmp_path / "v")[0]["argv"][-1]


def test_env_here_never_adds_a_second_opencv_package(monkeypatch, tmp_path):
    errors = {"cv2": "ImportError: libGL.so.1: cannot open shared object file"}
    env = fake_env(monkeypatch, {k: v for k, v in GOOD.items() if k != "cv2"}, errors, dists={"opencv-python": "5.0.0.93"})
    assert env.report(tmp_path / "v", here=True)[0]["argv"][0][1:3] == ["-m", "venv"]


def test_env_here_never_joins_a_contrib_opencv(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {k: v for k, v in GOOD.items() if k != "scipy"}, {"scipy": "ModuleNotFoundError: no"},
                   dists={"opencv-contrib-python": "5.0.0.93"})
    assert env.report(tmp_path / "v", here=True)[0]["argv"][0][1:3] == ["-m", "venv"]


def test_env_old_python(monkeypatch, tmp_path):
    import check_env
    monkeypatch.setattr(check_env, "PYTHONS", ((99, 0), (99, 1)))
    out, code = check_env.report(tmp_path / "v")
    assert code == 2 and out["status"] == "python-too-old"


def test_env_python_past_the_pins_gets_no_commands(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    monkeypatch.setattr(env, "PYTHONS", ((3, 10), (3, 10)))
    out, code = env.report(tmp_path / "v")
    assert code == 2 and out["status"] == "blocked" and "argv" not in out


def test_env_leaves_a_folder_it_did_not_make_alone(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "keep.txt").write_text("mine", encoding="utf-8")
    out, code = env.report(tmp_path / "v")
    assert code == 2 and out["status"] == "blocked" and "argv" not in out


def test_env_leaves_another_project_s_environment_alone(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    v = tmp_path / "v"
    env.venv_python(v).parent.mkdir(parents=True)
    env.venv_python(v).write_text("", encoding="utf-8")
    (v / "pyvenv.cfg").write_text("prompt = other\n", encoding="utf-8")
    assert env.report(v)[0]["status"] == "blocked"


def test_env_reuses_its_own_environment(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    v = tmp_path / "v"
    env.venv_python(v).parent.mkdir(parents=True)
    env.venv_python(v).write_text("", encoding="utf-8")
    (v / "pyvenv.cfg").write_text("prompt = 'refinish'\n", encoding="utf-8")
    out, _ = env.report(v)
    assert out["status"] == "install" and len(out["argv"]) == 1 and out["argv"][0][0] == str(env.venv_python(v))


def test_env_refuses_a_link_where_the_environment_would_go(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE)
    (tmp_path / "real").mkdir()
    try:
        (tmp_path / "v").symlink_to(tmp_path / "real", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("no symbolic links here")
    assert env.report(tmp_path / "v")[0]["status"] == "blocked"


def test_env_without_the_venv_module_says_what_to_install(monkeypatch, tmp_path):
    env = fake_env(monkeypatch, {}, GONE, venv_ok=False)
    out, code = env.report(tmp_path / "v")
    assert code == 2 and out["status"] == "blocked" and "python3-venv" in out["note"]


def test_env_commands_quote_for_each_shell():
    import check_env
    path = "C" + ":/Program Files/it's a&b/python.exe"
    posix = check_env.shell_commands([[path, "-m", "pip"]])["posix"][0]
    assert shlex.split(posix) == [path, "-m", "pip"]
    assert check_env.powershell_quote(path) == "'C" + ":/Program Files/it''s a&b/python.exe'"


def test_env_share_leaves_out_every_path(monkeypatch, tmp_path):
    marker = "private_folder_marker"
    errors = {"cv2": f"ImportError: cannot load /{marker}/cv2.so"}
    env = fake_env(monkeypatch, {k: v for k, v in GOOD.items() if k != "cv2"}, errors)
    out, _ = env.report(tmp_path / marker)
    shared = json.dumps(env.shareable(out))
    assert marker in json.dumps(out) and marker not in shared and str(tmp_path) not in shared
    assert env.shareable(out)["error_kinds"] == {"cv2": "ImportError"} and sys.executable not in shared


def test_env_script_changes_nothing(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPTS / "check_env.py")], cwd=tmp_path, capture_output=True, text=True,
                       encoding="utf-8")
    assert r.returncode in (0, 1), r.stderr[-500:]
    assert json.loads(r.stdout)["status"] in ("ok", "untested") and not list(tmp_path.iterdir())


def test_env_runs_with_the_standard_library_alone():
    tree = ast.parse((SCRIPTS / "check_env.py").read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert names <= set(sys.stdlib_module_names), names - set(sys.stdlib_module_names)


# --------------------------------------------------------------------------------------------------------- the workflow

def workflow():
    yaml = pytest.importorskip("yaml")
    d = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    d["on"] = d.get("on", d.get(True))                  # (YAML 1.1 reads the key `on` as true)
    return d


def test_workflow_reads_only():
    assert workflow()["permissions"] == {"contents": "read"}
    assert not [n for n, job in workflow()["jobs"].items() if "permissions" in job]


def test_workflow_runs_no_untrusted_trigger():
    assert set(workflow()["on"]) == {"push", "pull_request", "schedule", "workflow_dispatch"}
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request_target" not in text and "workflow_run" not in text and "secrets." not in text
    for field in ("title", "body", "head_ref", "head.ref", "head.label", "inputs."):
        assert not re.search(r"\$\{\{[^}]*" + re.escape(field), text), field


def test_workflow_pins_every_action_by_commit():
    for name, job in workflow()["jobs"].items():
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", step["uses"]), (name, step["uses"])


def test_workflow_keeps_no_credentials():
    for name, job in workflow()["jobs"].items():
        for step in job["steps"]:
            if "actions/checkout" in step.get("uses", ""):
                assert step["with"]["persist-credentials"] is False, name


def test_workflow_jobs_have_time_limits():
    assert all("timeout-minutes" in j for j in workflow()["jobs"].values())


REQUIRED = {"tests", "range", "install", "offline", "keys"}


def test_workflow_gate_needs_every_required_job():
    jobs = workflow()["jobs"]
    assert set(jobs["gate"]["needs"]) == REQUIRED <= set(jobs) and "always()" in jobs["gate"]["if"]
    env = jobs["gate"]["steps"][0]["env"]
    assert {v for v in env.values()} == {f"${{{{ needs.{n}.result }}}}" for n in REQUIRED}
    assert jobs["report"]["continue-on-error"] is True


def test_a_weekly_failure_shows():
    jobs = workflow()["jobs"]
    assert "continue-on-error" not in jobs["latest"]
    assert "schedule" in jobs["latest"]["if"] and "workflow_dispatch" in jobs["latest"]["if"]
    assert "latest" not in jobs["gate"]["needs"]


@pytest.mark.parametrize("failed", [None, *sorted(REQUIRED)])
@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped", ""])
def test_the_gate_passes_only_when_every_job_succeeded(failed, result):
    bash = shutil.which("bash")
    if not bash:
        pytest.skip("no bash here")
    step = workflow()["jobs"]["gate"]["steps"][0]
    env = {**os.environ}
    for key, value in step["env"].items():
        name = re.search(r"needs\.(\w+)\.", value).group(1)
        env[key] = result if name == failed else "success"
    r = subprocess.run([bash, "-c", step["run"]], env=env, capture_output=True, text=True)
    assert (r.returncode == 0) == (failed is None)


def test_workflow_covers_every_supported_python_and_system():
    rows = workflow()["jobs"]["tests"]["strategy"]["matrix"]["include"]
    assert {r["python-version"] for r in rows} == set(PINNED_PYTHONS)
    assert {r["os"].split("-")[0] for r in rows} == {"ubuntu", "macos", "windows"}
    assert {r["opencv"] for r in rows} == {"desktop", "headless"}
    assert all(r["requirements"] == ("requirements.txt" if r["opencv"] == "desktop" else "requirements-headless.txt")
               for r in rows)
    assert {r["end"] for r in workflow()["jobs"]["range"]["strategy"]["matrix"]["include"]} == {"oldest", "newest"}
    assert {"macos-latest", "macos-15-intel"} <= {r["os"] for r in workflow()["jobs"]["install"]["strategy"]["matrix"]["include"]}


def test_workflow_verifies_what_it_downloads():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(r"GITLEAKS_SHA256: [0-9a-f]{64}", text) and "sha256sum --check" in text
    assert "--redact" in text and "--retry" in text


def test_lint_findings_fail_the_build():
    runs = [s.get("run", "") for s in workflow()["jobs"]["tests"]["steps"]]
    assert any("ruff check" in r and "|| true" not in r for r in runs)


def test_the_offline_job_removes_the_network():
    run = " ".join(s.get("run", "") for s in workflow()["jobs"]["offline"]["steps"])
    assert "unshare --net" in run and "REFINISH_OFFLINE=1" in run


def test_bug_reports_ask_for_the_shareable_report():
    text = (ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").read_text(encoding="utf-8")
    assert "check_env.py --share" in text
