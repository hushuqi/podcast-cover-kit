"""Portable entry point. Select the backend before starting any job, never retry a failed write."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def swift_ready():
    try:
        return bool(shutil.which("swift") and all(
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=12).returncode == 0
            for cmd in (["xcrun", "--find", "swift"], ["swift", "--version"])))
    except (OSError, subprocess.TimeoutExpired):
        return False


def choose(platform, preference, probe=swift_ready):
    if preference not in ("auto", "swift", "python"):
        raise ValueError("PODCAST_COVER_ENGINE: auto, swift, python")
    if preference != "python" and platform == "darwin" and probe():
        return "swift"
    if preference == "swift":
        raise ValueError("需要 macOS 和可用的 Swift 工具链。")
    return "python"


def local_python():
    # Find the documented per-user venv in a fresh chat without requiring shell activation.
    if sys.prefix != sys.base_prefix or os.environ.get("VIRTUAL_ENV"):
        return None
    relative = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    root = Path.home()/".venvs/podcast-cover-kit"
    candidate = root/relative
    if (root/"pyvenv.cfg").is_file() and candidate.is_file() and candidate.absolute() != Path(sys.executable).absolute():
        return candidate
    return None


def main(args):
    engine = choose(sys.platform, os.getenv("PODCAST_COVER_ENGINE") or "auto")
    if args == ["--backend"]:
        print(engine)
        return 0
    analysis = args[:1] in (["--analyze"], ["--study"])
    if args[:1] == ["--analyze"]:
        args = args[1:]
    script = "analyze" if analysis else "export"
    if engine == "swift":
        return subprocess.call(["swift", str(Path(__file__).with_name(script + ".swift")), *args])
    if python := local_python():
        env = dict(os.environ, PODCAST_COVER_ENGINE="python", VIRTUAL_ENV=str(python.parent.parent))
        return subprocess.call([str(python), "-X", "utf8", str(Path(__file__).absolute()),
                                *(["--analyze"] if analysis else []), *args], env=env)
    if sys.version_info < (3, 10):
        raise ValueError("请使用 Python 3.10 或更高版本。")
    sys.dont_write_bytecode = True
    if analysis:
        import analyze as backend
    else:
        import export as backend
    return backend.cli(args)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
