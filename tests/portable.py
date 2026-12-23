"""Cross-platform integration checks. Use temporary synthetic assets only."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"scripts"
sys.path.insert(0, str(SCRIPTS))
import cover
import export
import kit_common
from kit_common import FORMATS, Fonts


def test_selection():
    def forbidden():
        raise AssertionError("Swift must not be probed")

    for os_id in ["linux", "win32", "cygwin"]:
        assert cover.choose(os_id, "auto", forbidden) == "python"
    assert cover.choose("darwin", "auto", lambda: True) == "swift"
    assert cover.choose("darwin", "auto", lambda: False) == "python"
    assert cover.choose("darwin", "python", forbidden) == "python"
    try:
        cover.choose("linux", "swift", forbidden)
    except ValueError:
        pass
    else:
        raise AssertionError("unavailable forced engine was accepted")
    print("OK selection and unavailable Swift")


def test_job(wd):
    home = wd/"用户 Home"
    env = dict(os.environ, CODEX_HOME=str(home), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    for k in ("PODCAST_COVER_HOME", "PODCAST_COVER_PROFILES", "PODCAST_COVER_ENGINE"):
        env.pop(k, None)

    def run(script, *args, fail=None, engine=None):
        cmd = [sys.executable, str(script), *map(str, args)]
        options = dict(env, PODCAST_COVER_ENGINE=engine) if engine else env
        p = subprocess.run(cmd, cwd=wd, env=options, encoding="utf-8", capture_output=True, timeout=120)
        if fail:
            assert p.returncode != 0 and fail in p.stderr, (cmd, p.returncode, p.stderr)
        else:
            assert p.returncode == 0, (cmd, p.stdout, p.stderr)
        return p.stdout.strip()

    run(SCRIPTS/"install.py")
    run(SCRIPTS/"install.py")
    entry = home/"skills/podcast-cover-kit/scripts/cover.py"
    native = run(entry, "--backend")
    assert native == cover.choose(sys.platform, "auto")
    assert run(entry, "--version") == "2.4.0"

    def python(*args, **kwargs):
        return run(entry, *args, engine="python", **kwargs)

    assert python("--backend") == "python"
    assert python("--version") == "2.4.0"
    if os.name == "posix":
        selected = subprocess.check_output(["sh", str(entry.with_suffix("")), "--backend"], cwd=wd,
                                           env=env, encoding="utf-8").strip()
        assert selected == native
    print("OK installed package, native launcher", sys.platform, native)

    src = wd/"素材 有空格"
    src.mkdir()
    job = src/"任务.json"

    def put(data):
        job.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        return job

    logo = Image.new("RGBA", (160, 56), (255, 0, 0, 255))
    pen = ImageDraw.Draw(logo)
    pen.rectangle((2, 2, 157, 53), fill=(0, 255, 0, 255))
    pen.rectangle((6, 6, 153, 49), fill=(0, 0, 0, 0))
    logo.save(src/"角标.png")
    data = dict(show="《中文播客》", title="城市里的树，谁来照顾？", keywords=["谁来照顾？"],
                subtitle="从一棵树说起", choice=2, prefix="城市 观察", logo="角标.png",
                panelStyles={"02": {"layouts": {"square": {"textBox": [212, 40, 1076, 644]}}}},
                covers={k: {"solid": True} for k in FORMATS})
    designs = []
    for i in range(1, 7):
        path = put(dict(data, choice=i))
        planned = json.loads(python("--plan", path))
        designs.append(planned)
        if native == "swift":
            swift = json.loads(run(entry, "--plan", path))
            for k in ("layouts", "colors", "focusScale", "direction", "preset", "version"):
                assert planned[k] == swift[k], (i, k)
    square = designs[1]["layouts"]["square"]
    x, y, w, h = square["logoBox"]
    assert square["textBox"][1]-(y+h) == 60 and 2*x + w == 1500
    assert "谁来照顾" in python("--brief", put(data), "02")
    assert json.loads(python("--status", job))["next"] == "render"
    assert not (wd/".podcast-cover-kit").exists()
    print("OK six presets, 02 header, job-relative paths and metadata")
    destination = wd/"输出 PNG"
    summary = python(job, destination)
    assert "谁来照顾？" in summary
    pngs = list(destination.glob("*.png"))
    assert len(pngs) == 4
    for path in pngs:
        with Image.open(path) as image:
            assert image.mode == "RGB" and image.format == "PNG"
            assert path.stem.endswith("%dx%d" % image.size)
            if image.size == (1500, 1500):
                square_file = path
                assert image.getpixel((670, 83)) == image.getpixel((829, 138)) == (255, 0, 0)
                assert image.getpixel((750, 110)) == (16, 23, 32)
                assert len(image.crop((0, 182, 1500, 242)).getcolors()) == 1
    assert {tuple(map(int, p.stem.split("_")[-1].split("x"))) for p in pngs} == set(FORMATS.values())
    python(job, destination, fail="文件已存在")
    metrics = json.loads(python("--study", square_file, "--region", "212,242,1076,644"))
    assert metrics["platform"] == "square" and len(metrics["rows"]) >= 2
    assert "标题" not in json.dumps(metrics, ensure_ascii=False)
    ref = json.loads(python("--analyze", square_file, "--logo", "670,40,160,142"))
    assert ref["layouts"]["square"]["align"] == "center"
    assert "logoBox" in ref["layouts"]["square"]
    print("OK four RGB PNGs, visible logo corners, transparent center, reference and study")
    python("--remember", job, "--with-logo")
    record = wd/".podcast-cover-kit/中文播客.json"
    doc = json.loads(record.read_text(encoding="utf-8"))
    assert base64.b64decode(doc["logo"]) == (src/"角标.png").read_bytes()
    assert set(doc) == {"style", "show", "logo"}
    # Swift accepts UTF-8 JSON without BOM. Exchange the actual profile, including its logo.
    job.write_text(json.dumps({"show": "中文播客"}, ensure_ascii=False), encoding="utf-8")
    assert json.loads(run(entry, "--status", job))["hasSavedLogo"]
    assert json.loads(python("--plan", job)) == designs[1]
    if native == "swift":
        assert json.loads(run(entry, "--plan", job)) == designs[1]
        other = {"show": "另一档", "choice": 5, "logo": "角标.png"}
        job.write_text(json.dumps(other), encoding="utf-8")
        run(entry, "--remember", job, "--with-logo")
        put({"show": "另一档"})
        assert json.loads(python("--status", job))["hasSavedLogo"]
        assert json.loads(python("--plan", job))["preset"] == designs[4]["preset"]
    print("OK opt-in profile, logo byte equality and engine interchange where available")

    # A user may supply a file whose PostScript name is absent from all preset lists.
    catalog = Fonts()
    selected = catalog.defaults("中文播客城市里的树，谁来照顾？")["title"]
    file = catalog.entries[selected][0]
    custom = dict(data, fontFiles=[str(file)], style={"fonts": dict.fromkeys(("title","keyword","subtitle"), selected)})
    with patch.object(kit_common, "font_roots", return_value=[]), patch.object(kit_common, "FAMILIES", ()):
        preview = wd/"预览.png"
        assert export.cli(["--preview", str(put(custom)), str(preview)]) == 0
        with Image.open(preview) as image:
            assert image.size == (1280, 2263)
    print("OK six-panel preview with only an explicitly supplied font")
    bad = dict(data, style={"fonts": {"title": "Missing-Test-Font"}})
    python(put(bad), wd/"缺字", fail="缺少字体")
    data["covers"]["wechat"] = {"file": "角标.png"}
    python(put(data), wd/"不应存在", fail="比例偏差")
    assert not (wd/"不应存在").exists()
    entry.write_text("# user-edited\n", encoding="utf-8")
    run(SCRIPTS/"install.py", fail="未覆盖")
    assert entry.read_text(encoding="utf-8") == "# user-edited\n"
    print("OK invalid font, bad source aspect ratio, no partial delivery and protected install")


if __name__ == "__main__":
    test_selection()
    with TemporaryDirectory() as tmp:
        test_job(Path(tmp))
