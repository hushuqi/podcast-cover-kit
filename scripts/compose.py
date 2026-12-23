"""Measure ink before drawing. All positions and clearances are in final output pixels."""
from io import BytesIO
from math import floor
import re
import unicodedata

from PIL import Image, ImageDraw, ImageOps
from kit_common import FORMATS, LABELS, log, read_image, require, validate_box

CLOSE = "，。！？：、；）】》」』…,.!?:;”’％%)]"
OPEN = "《「『【（“‘(["


def roles_for(title, words):
    roles = ["title"] * len(title)
    for word in words:
        require(word and word in title, f"关键词为空或未在主标题中找到 {word}")
        for hit in re.finditer(re.escape(word), title):
            roles[hit.start():hit.end()] = ["keyword"] * len(word)
    return roles


def check_text(fonts, style, title, subtitle, words):
    roles = roles_for(title, words)
    for key, name in style["fonts"].items():
        text = subtitle if key == "subtitle" else "".join(c for c, k in zip(title, roles) if k == key)
        fonts.check(name, text)
    return roles


def protected(text, words):
    blocked = set()
    for match in re.finditer(r"[A-Za-z0-9]+(?:[.+_-][A-Za-z0-9]+)*", text):
        blocked.update(range(match.start()+1, match.end()))
    for word in filter(None, words):
        for match in re.finditer(re.escape(word), text):
            blocked.update(range(match.start()+1, match.end()))
    for i, c in enumerate(text):
        if c in CLOSE or c.isspace() or unicodedata.combining(c):
            blocked.add(i)
        if c in OPEN:
            blocked.add(i+1)
    return blocked - {0, len(text)}


def groups_for(title, lines, focus, blocked):
    if lines is not None:
        require(isinstance(lines, list) and "".join(lines) == title and all(x.strip() for x in lines),
                "lines 逐行拼接必须与完整标题相同，请保留标点和空格")
    plain = [(part, False) for part in (lines or [title])]
    if not focus:
        return plain
    start = title.index(focus)
    end = start + len(focus)
    while start and title[start-1] in OPEN:
        start -= 1
    while end < len(title) and title[end] in CLOSE:
        end += 1
    target = title[start:end]
    if lines is None:
        parts = [t for t in (title[:start], target, title[end:]) if t]
        if start in blocked or end in blocked or any(len(p.strip()) < 2 for p in parts if p != target):
            return plain
    else:
        parts = lines
    offset, groups = 0, []
    for part in parts:
        groups.append((part, offset == start and part == target))
        offset += len(part)
    return groups


class TypeBlock:
    def __init__(self, fonts, style, width):
        self.fonts = fonts
        self.style = style
        self.width = width

    def rows(self, text, roles, size, blocked, manual, focus=False, track=0):
        # At double resolution fractional tracking and small stroke adjustments survive downsampling.
        pts = max(2, round(size*2))
        faces = {role: self.fonts.font(self.style["fonts"][role], pts) for role in set(roles)}
        stroke = self.style.get("subtitleStroke" if roles[0] == "subtitle" else "stroke", 0)
        if focus and stroke:
            stroke = min(3, stroke+.32)
        edge = round(pts*stroke/200)
        chars = [(c, role, faces[role].getlength(c) + track*pts) for c, role in zip(text, roles)]
        result, start = [], 0
        while start < len(text):
            length, last = 0, start
            for i in range(start, len(chars)):
                length += chars[i][2]
                if length > 2*self.width + (pts if manual else 1):
                    break
                if i+1 not in blocked:
                    last = i+1
            if last <= start or (manual and last < len(text)):
                return None
            # Position all weights on a common baseline. Use optical edges, including side bearings.
            part = chars[start:last]
            extents = [faces[role].getbbox(c, anchor="ls", stroke_width=edge) for c, role, _ in part]
            top = min(b[1] for b in extents)
            bottom = max(b[3] for b in extents)
            if bottom == top:
                return None
            pad = pts
            layer = Image.new("RGBA", (pad*2 + round(sum(t[2] for t in part)), bottom-top+4))
            pen = ImageDraw.Draw(layer)
            x = pad
            for c, role, advance in part:
                pen.text((round(x), 2-top), c, anchor="ls", font=faces[role],
                         fill=self.style["colors"][role], stroke_width=edge)
                x += advance
            bounds = layer.getbbox()
            if not bounds or bounds[2]-bounds[0] > 2*self.width:
                return None
            layer = layer.crop(bounds)
            result.append((text[start:last], layer))
            start = last
        return result


def typeset(canvas, ctx, style, key, art, preview=False):
    j, fonts = ctx.job, ctx.fonts
    title, sub = j["title"], j.get("subtitle", "")
    require(title.strip() and not re.search(r"[\r\n\u2028\u2029]", title+sub),
            "使用非空单行标题，按平台用 lines 控制换行")
    words = ctx.words(style)
    roles = check_text(fonts, style, title, sub, words)
    layout = style["layouts"][key]
    x, y, width, height = layout["textBox"]
    block = TypeBlock(fonts, style, width)
    keep = words + j.get("keepTogether", [])
    lines = art.get("lines", ctx.panel("panelLines", style) if key == "square" else None)
    w, h = FORMATS[key]
    scale = min(1.72 if w > h else 3, style.get("focusScale", 1))
    groups = groups_for(title, lines, words[0] if words and scale > 1 else None, protected(title, keep))
    featured = any(f for _, f in groups)
    modern = "focusScale" in style

    def fit(size):
        gap = size*(.105 if featured else .17)
        extra = size*(.045 if featured else .12) if sub else 0
        position, rows = 0, []
        for text, focus in groups:
            weights = ["keyword"]*len(text) if focus else roles[position:position+len(text)]
            if focus:
                fonts.check(style["fonts"]["keyword"], text)
            parts = block.rows(text, weights, size*scale if focus else size, protected(text, keep),
                               lines is not None or focus, focus, .012 if focus else (-.01 if featured else 0))
            if not parts or (featured and not lines and len(parts) > 1 and len(parts[-1][0].strip()) < 2):
                return None
            position += len(text)
            rows.extend(parts)
        captions = []
        if sub:
            pts = size*(.79 if featured else .69 if modern else .51)
            length = fonts.font(style["fonts"]["subtitle"], round(pts*2)).getlength(sub)/2
            if modern and width < length < width*1.37:
                pts *= width/length*.992
            captions = block.rows(sub, ["subtitle"]*len(sub), pts, protected(sub, []), False)
            if not captions or len(captions) > 2:
                return None
        rows = captions + rows
        total = sum(img.height/2 for _, img in rows) + gap*(len(rows)-1) + extra
        if total <= height:
            return size, rows, total, len(captions), gap, extra

    best = None
    for attempt in range(2):
        lo, hi = max(15, w//50), min(height, int(w*.22))
        while lo <= hi:
            mid = (lo+hi)//2
            result = fit(mid)
            if result:
                best, lo = result, mid+1
            else:
                hi = mid-1
        if best or not featured:
            break
        featured = modern = False
        groups = groups_for(title, lines, None, set())
    require(best, f"{LABELS[key]} 标题放不下，请放大文字框或重新断行，未截断文字")
    size, rows, total, captions, gap, extra = best
    require("".join(t for t, _ in rows) == sub+title, "排字与原文不一致")
    top = y+(height-total)/2
    align = {"left": 0, "center": .5, "right": 1}[layout["align"]]
    for i, (_, img) in enumerate(rows):
        if i == captions:
            top += extra
        rw, rh = max(1, round(img.width/2)), max(1, round(img.height/2))
        pos = (x+round((width-rw)*align), min(round(top), y+height-rh))
        overlay = img.resize((rw, rh), Image.Resampling.LANCZOS)
        canvas.paste(overlay, pos, overlay)
        top += img.height/2 + gap
    if not preview:
        print(f"{LABELS[key]} 字号 {size}，强调行 {int(size*scale) if featured else 0}，排版",
              " / ".join(t for t, _ in rows))


def place(canvas, layer, box, label, preview=False, mark=False):
    x, y, width, height = validate_box(box, canvas.size, label)
    factor = min(width/layer.width, height/layer.height)
    w, h = (max(1, floor(n*factor+.5)) for n in layer.size)
    x, y = x+(width-w)//2, y+(height-h)//2
    if not preview:
        print(f"{label} 左上角 ({x},{y})，{w}×{h}")
    patch = layer.resize((w, h), Image.Resampling.LANCZOS)
    area = (x, y, x+w, y+h)
    before = canvas.crop(area).tobytes() if mark else None
    canvas.paste(patch, (x, y), patch)
    if mark:
        require(before != canvas.crop(area).tobytes(), f"{label} 未产生可见变化，请核对透明度或重复标识")


def png(canvas):
    buf = BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def render(ctx, style, key, art, logo):
    size = FORMATS[key]
    canvas = Image.new("RGB", size, "white")
    if art.get("file") and not art.get("solid"):
        base = read_image(ctx.path(art["file"]))
        ratio = (base.width/base.height)/(size[0]/size[1])
        require(max(ratio, 1/ratio) <= 1.03, f"{LABELS[key]} 底稿比例偏差超过 3%，请先重排或扩图")
        layer = ImageOps.fit(base, size, Image.Resampling.LANCZOS)
        canvas.paste(layer, (0, 0), layer)
    elif not art.get("file") and art.get("solid") and ctx.job.get("title"):
        canvas.paste(style["colors"]["background"], (0, 0, *size))
    else:
        raise ValueError("请提供 file 底稿或明确使用 solid 和 title")
    for i, item in enumerate(art.get("photos", []), start=1):
        place(canvas, read_image(ctx.path(item["file"])), item["box"], f"{LABELS[key]} 人物图层 {i}")
    if "title" in ctx.job:
        typeset(canvas, ctx, style, key, art)
    if not art.get("omitLogo"):
        require(logo is not None, "缺少 Logo 原图")
        place(canvas, logo, style["layouts"][key]["logoBox"], LABELS[key]+" Logo", mark=True)
    return png(canvas)


def proof(ctx):
    j, fonts = ctx.job, ctx.fonts
    require(j.get("title", "").strip(), "预览需要本期标题")
    panels = j.get("previewArt", {})
    sheet = read_image(ctx.path(j["previewSheet"])) if "previewSheet" in j else None
    if sheet:
        require(abs(sheet.width*1.5/sheet.height-1) < .01 and sheet.width >= 64,
                "previewSheet 需要 2:3 竖图，内含两列三行等大方图")
    elif panels:
        require(len(panels) == 6, "没有 previewSheet 时请通过 previewArt 提供六张本期方图")
    board = Image.new("RGB", (1280, 2263), "#F8F7F3")
    ink, red, gray = "#17171A", "#CD3D24", "#575761"
    labels = "仅排字预览选个封面风格《》播客封面本期推荐帮我选回复编号就好，也可以发喜欢的封面01234567"
    title_face = fonts.defaults(labels + "".join(ctx.names) + (ctx.show or ""))["title"]

    def label(text, x, y, size, limit, color=ink, right=False):
        fonts.check(title_face, text)
        face = fonts.font(title_face, size)
        while face.getlength(text) > limit and size > 10:
            size -= 1
            face = fonts.font(title_face, size)
        require(face.getlength(text) <= limit, "节目名过长，请使用简称")
        ImageDraw.Draw(board).text((x, y), text, font=face, fill=color, anchor="rm" if right else "lm")

    plain = not panels and not sheet
    if plain:
        log("仅排字预览。请用 --brief 生成本期构图说明并配好本期底图。")
    label("仅排字预览" if plain else "选个封面风格", 52, 72, 62, 670)
    label(f"《{ctx.show}》" if ctx.show else "播客封面", 1228, 74, 36, 448, gray, True)
    for i, name in enumerate(ctx.names):
        pid = f"{i+1:02}"
        style = ctx.preset(i)
        layout = style["layouts"]["square"]
        ctx.check_boxes(style, preview=True)
        square = Image.new("RGB", FORMATS["square"], style["colors"]["background"])
        layer = None
        if pid in panels:
            layer = read_image(ctx.path(panels[pid]))
            require(layer.width == layer.height, f"previewArt {pid} 需要正方形底图")
        elif sheet:
            w, h = sheet.width//2, sheet.height//3
            side = min(w, h)
            pad = max(1, side//160)
            x, y = i%2*w+(w-side)//2, i//2*h+(h-side)//2
            layer = sheet.crop((x+pad, y+pad, x+side-pad, y+side-pad))
        if layer:
            layer = layer.resize(square.size, Image.Resampling.LANCZOS)
            square.paste(layer, (0, 0), layer)
        typeset(square, ctx, style, "square", j.get("covers", {}).get("square", {}), True)
        mark = ctx.logo(pid)
        if mark is not None:
            place(square, mark, layout["logoBox"], "Logo", True, mark=True)
        x, y = 52+i%2*606, 148+i//2*653
        board.paste(square.resize((570, 570), Image.Resampling.LANCZOS), (x, y))
        label(pid, x+2, y+606, 36, 58, red)
        label(name, x+74, y+606, 36, 303)
        if i+1 == ctx.suggestion:
            label("本期推荐", x+568, y+606, 29, 157, red, True)
    board.paste("#272729", (52, 2115, 1228, 2117))
    label("07", 54, 2177, 38, 62, red)
    label("帮我选", 129, 2177, 38, 212)
    label("回复编号就好，也可以发喜欢的封面", 1228, 2180, 32, 817, gray, True)
    return png(board)
