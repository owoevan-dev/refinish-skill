"""What running the skill does and does not do: no network, no code from its inputs, and nothing about the machine in
what it writes."""
import ast
import json
import os
import socket
import subprocess
import sys

import cv2
import pytest

from conftest import SCRIPTS, SKILL, draw_figure


NETWORK = {"socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "poplib", "imaplib",
           "telnetlib", "xmlrpc", "websocket", "websockets", "paramiko", "boto3", "huggingface_hub"}
RUNS_CODE = {"pickle", "marshal", "shelve", "dill", "cloudpickle"}


def shipped_scripts():
    return sorted(SCRIPTS.glob("*.py"))


def imports(tree):
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    return names | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}


@pytest.mark.parametrize("script", shipped_scripts(), ids=lambda p: p.name)
def test_scripts_import_nothing_that_talks_to_a_network(script):
    assert not imports(ast.parse(script.read_text(encoding="utf-8"))) & NETWORK


@pytest.mark.parametrize("script", shipped_scripts(), ids=lambda p: p.name)
def test_scripts_never_run_code_from_their_inputs(script):
    tree = ast.parse(script.read_text(encoding="utf-8"))
    assert not imports(tree) & RUNS_CODE
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            bare = name if isinstance(f, ast.Name) else ""
            assert bare not in ("eval", "exec", "compile"), (script.name, n.lineno)
            assert name not in ("system", "popen"), (script.name, n.lineno)
            if bare == "__import__":                    # only names from a fixed table in the script, never from a file
                assert script.name in ("refinish.py", "check_env.py"), (script.name, n.lineno)
            assert not any(k.arg == "shell" for k in n.keywords), (script.name, n.lineno)
            if name == "load" and isinstance(f, ast.Attribute) and getattr(f.value, "id", "") == "yaml":
                pytest.fail(f"{script.name}:{n.lineno} yaml.load")
            if name == "load" and isinstance(f, ast.Attribute) and getattr(f.value, "id", "") == "np":
                assert not any(k.arg == "allow_pickle" for k in n.keywords), (script.name, n.lineno)


def test_only_the_style_fitter_starts_a_process():
    """It runs refinish.py beside it. Everything else stays in one process."""
    users = {p.name for p in shipped_scripts() if "subprocess" in imports(ast.parse(p.read_text(encoding="utf-8")))}
    assert users <= {"fit_style.py", "check_env.py"}, users


GUARD = """
import runpy, socket, sys
def refuse(*a, **k):
    raise RuntimeError("a network call")
socket.socket = refuse
socket.create_connection = refuse
socket.getaddrinfo = refuse
sys.argv = sys.argv[1:]
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def no_network(script, *args, cwd=None):
    r = subprocess.run([sys.executable, "-c", GUARD, (SCRIPTS / script).as_posix(), *map(str, args)], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert "a network call" not in r.stderr and "Traceback" not in r.stderr, r.stderr[-800:]
    assert r.returncode in (0, 1), r.stderr[-800:]
    return r


@pytest.fixture(scope="module")
def private_run(tmp_path_factory):
    """The whole workflow, with no network, in a folder whose name no output has any reason to carry."""
    marker = "marker_private_folder_q7z"
    d = tmp_path_factory.mktemp("run") / marker
    d.mkdir()
    cv2.imwrite(str(d / "drawn.png"), draw_figure())
    no_network("check_input.py", "drawn.png", cwd=d)
    no_network("prep.py", "drawn.png", "image.png", "--scale", "2", cwd=d)
    no_network("auto_parts.py", "image.png", "subject.json", cwd=d)
    no_network("refinish.py", "subject.json", SKILL / "styles" / "tv-cel.json", "cel.png", cwd=d)
    (d / "card.json").write_text(json.dumps({"format": "refinish-palette/1", "name": "t", "kinds": {"hair": "#3f5f8a"}}),
                                 encoding="utf-8")
    no_network("palette.py", "apply", "subject.json", "card.json", "carded.json", cwd=d)
    no_network("refinish.py", "carded.json", SKILL / "styles" / "film-everyday-cel.json", "recoloured.png", cwd=d)
    return d, marker


def test_the_workflow_runs_with_the_network_cut(private_run):
    assert (private_run[0] / "recoloured.png").stat().st_size > 1000


def test_files_it_writes_do_not_name_the_folder(private_run):
    """A subject or a picture passed to someone else says nothing of where it was made, in any encoding."""
    d, marker = private_run
    needles = [marker.encode(e) for e in ("utf-8", "utf-16-le", "utf-16-be")]
    leaks = [p.name for p in d.rglob("*") if p.is_file() and any(n in p.read_bytes() for n in needles)]
    assert not leaks, leaks


def test_pictures_it_writes_carry_no_metadata(private_run):
    Image = pytest.importorskip("PIL.Image")
    d, _ = private_run
    pics = [p for p in d.rglob("*") if p.suffix.lower() in (".png", ".jpg")]
    assert len(pics) >= 5
    for p in pics:
        with Image.open(p) as im:
            extra = set(im.info) - {"dpi", "jfif", "jfif_version", "jfif_unit", "jfif_density", "gamma", "srgb"}
            assert not extra and not im.getexif(), (p.name, extra)


@pytest.mark.skipif(not os.environ.get("REFINISH_OFFLINE"), reason="only inside CI's network namespace")
def test_the_kernel_has_really_removed_the_network():
    s = socket.socket()
    s.settimeout(3)
    with pytest.raises(OSError):
        s.connect(("1.1.1.1", 53))
    s.close()
