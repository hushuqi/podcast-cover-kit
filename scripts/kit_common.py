"""Shared validation, file handling and exact face selection for the Python backend."""
import functools
import io
import json
import logging
import os
from pathlib import Path
import sys

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

FORMATS = {"square": (1500, 1500), "bili": (1280, 720), "channels": (1280, 1600), "wechat": (900, 383)}
LABELS = dict(zip(FORMATS, ("小宇宙", "B站", "微信视频号", "微信公众号")))
SUFFIXES = {".otf", ".ttf", ".ttc", ".otc"}
FAMILIES = (
    ("SourceHanSansSC-Heavy", "SourceHanSansSC-Bold"), ("SourceHanSansCN-Heavy", "SourceHanSansCN-Bold"),
    ("NotoSansCJKsc-Black", "NotoSansCJKsc-Bold"), ("SourceHanSansSC-Bold",)*2,
    ("SourceHanSansCN-Bold",)*2, ("PingFangSC-Semibold",)*2, ("NotoSansCJKsc-Bold",)*2,
    ("NotoSansSC-Black", "NotoSansSC-Bold"), ("NotoSansSC-Bold",)*2, ("MicrosoftYaHei-Bold",)*2,
    ("MicrosoftYaHeiUI-Bold",)*2, ("NotoSansCJKsc-Regular",)*2, ("NotoSansSC-Regular",)*2,
    ("SourceHanSansCN-Regular",)*2, ("SourceHanSansSC-Regular",)*2,
    ("MicrosoftYaHei",)*2, ("SimHei",)*2, ("WenQuanYiZenHei",)*2, ("DroidSansFallback",)*2,
)


def log(*args):
    print(*args, file=sys.stderr)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def guarded(command, args):
    try:
        command(args)
        return 0
    except ImportError as exc:
        log(f"缺少 Python 依赖 {exc.name}，请在同一 Python 环境安装依赖")
        log(f'"{sys.executable}" -m pip install -r "{Path(__file__).with_name("requirements.txt")}"')
    except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        log("封面制作失败", exc)
    return 1


def read_json(path):
    try:
        raw = path.read_bytes()
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        data = json.loads(raw.decode(encoding))
    except (OSError, ValueError) as exc:
        raise ValueError(f"读取 {path} 失败 {exc}") from exc
    require(isinstance(data, dict), "请提供 JSON 对象")
    return data


def dump(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)


def exclusive(path, payload, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, mode)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def validate_box(box, size, label="文字"):
    require(isinstance(box, list) and len(box) == 4 and all(type(v) is int for v in box),
            f"{label} 框应为四个整数")
    x, y, w, h = box
    require(min(x, y) >= 0 and min(w, h) > 0 and x+w <= size[0] and y+h <= size[1], f"{label} 框越界")
    return box


def touching(a, b, pad=0):
    x, y, w, h = a
    u, v, s, t = b
    return x < u+s+pad and u < x+w+pad and y < v+t+pad and v < y+h+pad


def read_image(source):
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as image:
            return ImageOps.exif_transpose(image).convert("RGBA")
    except (OSError, Image.DecompressionBombError, ValueError) as exc:
        raise ValueError("无法读取图片，请检查原件 " + ("Logo" if isinstance(source, bytes) else str(source))) from exc


def font_roots():
    home = Path.home()
    for item in os.getenv("PODCAST_COVER_FONT_DIR", "").split(os.pathsep):
        if item:
            yield Path(item).expanduser()
    if sys.platform == "win32":
        yield Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        yield Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local")) / "Microsoft/Windows/Fonts"
    elif sys.platform == "darwin":
        yield home / "Library/Fonts"
        yield Path("/Library/Fonts")
        yield Path("/System/Library/Fonts")
        yield from Path("/System/Library/AssetsV2").glob("com_apple_MobileAsset_Font*/*/AssetData")
    else:
        yield home / ".fonts"
        yield Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "fonts"
        for root in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(os.pathsep):
            if root:
                yield Path(root) / "fonts"


def faces(path):
    from fontTools.ttLib import TTFont, TTCollection
    logging.getLogger("fontTools").setLevel(logging.ERROR)
    try:
        with path.open("rb") as stream:
            is_collection = stream.read(4) == b"ttcf"
        if is_collection:
            with TTCollection(path, lazy=True) as collection:
                return [f["name"].getDebugName(6) for f in collection.fonts]
        with TTFont(path, lazy=True) as font:
            return [font["name"].getDebugName(6)]
    except Exception as exc:
        raise ValueError(f"无法读取字体文件 {path}") from exc


class Fonts:
    def __init__(self, explicit=()):
        self.entries = {}
        self._scanned = False
        for path in explicit:
            names = faces(path)
            require(any(names), f"无法读取字体 {path}")
            for i, name in enumerate(names):
                if name:
                    self.entries[name] = (path, i)
            log("本次可用字体", ", ".join(filter(None, names)))
        self.explicit = tuple(self.entries)

    def scan(self):
        if self._scanned:
            return self.entries
        self._scanned = True
        for root in font_roots():
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if path.suffix.lower() not in SUFFIXES or path.name.startswith("."):
                    continue
                try:
                    for index, name in enumerate(faces(path)):
                        if name:
                            self.entries.setdefault(name, (path, index))
                except ValueError:
                    continue
        return self.entries

    @functools.lru_cache(maxsize=24)
    def chars(self, name):
        from fontTools.ttLib import TTFont
        if name not in self.entries:
            self.scan()
        require(name in self.entries, f"缺少字体 {name}。请用 --fonts 查询或用 fontFiles 提供文件。")
        path, index = self.entries[name]
        with TTFont(path, fontNumber=index, lazy=True) as font:
            return {chr(k) for k, glyph in (font.getBestCmap() or {}).items() if glyph != ".notdef"}

    def check(self, name, text):
        missing = "".join(sorted(c for c in set(text) - self.chars(name) if not c.isspace()))
        require(not missing, f"{name} 不能原样显示「{missing}」。请提供支持这些字符的字体。")

    def pick(self, options, text):
        self.scan()
        for name in options:
            if name not in self.entries:
                continue
            try:
                self.check(name, text)
                return name
            except (ValueError, OSError):
                continue
        return None

    @functools.lru_cache(maxsize=12)
    def defaults(self, text):
        options = [a for a, _ in FAMILIES] + list(self.explicit)
        if text and text.isascii():
            options += ["DejaVuSans-Bold", "Arial-BoldMT", "LiberationSans-Bold"]
        chosen = self.pick(options, text)
        # A custom override can still supply every face even without a system CJK family.
        if not chosen:
            chosen = self.pick(options, "") or "NotoSansCJKsc-Bold"
        companion = dict(FAMILIES).get(chosen, chosen)
        sub = self.pick([companion], text) or chosen
        return {"title": chosen, "keyword": chosen, "subtitle": sub}

    @functools.lru_cache(maxsize=6)
    def font_bytes(self, name):
        return self.entries[name][0].read_bytes()

    @functools.lru_cache(maxsize=5)
    def font(self, name, size):
        from PIL import ImageFont
        self.chars(name)
        path, index = self.entries[name]
        # FreeType can read the face directly except for some non-ASCII Windows paths.
        fp = io.BytesIO(self.font_bytes(name)) if sys.platform == "win32" and not str(path).isascii() else str(path)
        return ImageFont.truetype(fp, size, index=index, layout_engine=ImageFont.Layout.BASIC)
