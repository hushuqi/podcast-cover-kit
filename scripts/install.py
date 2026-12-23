"""Copy a release into the current user's Codex home without changing their Python environment."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from uuid import uuid4

from kit_common import guarded, log, require

SOURCE = Path(__file__).resolve().parent.parent
FILES = ("SKILL.md", "agents/openai.yaml", "references/styles.md",
         "scripts/export.swift", "scripts/analyze.swift", "scripts/cover", "scripts/cover.py",
         "scripts/compose.py", "scripts/export.py", "scripts/analyze.py", "scripts/kit_common.py",
         "scripts/presets.json", "scripts/requirements.txt")


def known_versions():
    # Share the allowlist of unmodified files with the standalone macOS installer.
    manifest = SOURCE/"scripts/install.command"
    if not manifest.exists():
        return set()
    return set(re.findall(r"^previous\d*\[([^\]]+)\]=([a-f0-9]{40})$", manifest.read_text(encoding="utf-8"), re.M))


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data, usedforsecurity=False).hexdigest()


def install(args):
    require(not args, "用法 python scripts/install.py")
    require(sys.version_info >= (3, 10), "需要 Python 3.10 或更高版本")
    home = Path(os.getenv("CODEX_HOME") or Path.home()/".codex").expanduser()
    require(home.is_absolute(), "请使用绝对路径设置 CODEX_HOME")
    dest = home/"skills/podcast-cover-kit"
    require(not dest.is_symlink() and not (dest/".git").exists(), "请在原 Git 项目或原始目录中更新")
    require(not dest.exists() or dest.is_dir(), "安装路径必须是目录")
    known = known_versions()
    changed = False
    for rel in FILES:
        file = SOURCE/rel
        require(file.is_file() and not file.is_symlink(), f"请先解压完整安装包，缺少 {rel}")
        old = dest/rel
        require(not old.is_symlink() and not old.parent.is_symlink(), f"请先核对符号链接 {rel}")
        if old.exists():
            data = old.read_bytes()
            if data == file.read_bytes():
                continue
            require((rel, git_blob(data)) in known, f"已有本地修改，未覆盖 {rel}")
        changed = True
    if not changed:
        return log("文件一致，无需重复安装。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    backup = home/"backups"/("podcast-cover-kit-"+uuid4().hex)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        stage = Path(scratch)/"new"
        if dest.exists():
            shutil.copytree(dest, stage, symlinks=True)
        for rel in FILES:
            target = stage/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE/rel, target)
            require((SOURCE/rel).read_bytes() == target.read_bytes(), "复制失败 "+rel)
        if os.name != "nt":
            (stage/"scripts/cover").chmod(0o755)
        if dest.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            dest.rename(backup)
            log("已备份", backup)
        try:
            stage.rename(dest)
        except BaseException:
            if backup.exists() and not dest.exists():
                backup.rename(dest)
            raise
    log("已安装播客四端封面 2.4.0", dest)
    try:
        import PIL
        import fontTools
        log("Pillow", PIL.__version__, "fontTools", fontTools.__version__)
    except ImportError:
        log("运行 Python 版前需在所选 Python 环境安装依赖")
        log(f'"{sys.executable}" -m pip install -r "{dest / "scripts/requirements.txt"}"')


if __name__ == "__main__":
    sys.exit(guarded(install, sys.argv[1:]))
