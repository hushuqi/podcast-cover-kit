"""Local reference analysis. Estimate color, line groups and weight, without OCR or retained images."""
import argparse
from collections import Counter
from math import ceil, log as ln
from pathlib import Path
import sys

from kit_common import FORMATS, Fonts, dump, guarded, log, read_image, require, validate_box


def spans(indices, gap):
    first = last = None
    for n in indices:
        if first is None or n-last > gap+1:
            if first is not None:
                yield first, last+1
            first = n
        last = n
    if first is not None:
        yield first, last+1


def palette(colors):
    bins = {}
    for (r, g, b), n in colors.items():
        key = (r//16, g//16, b//16)
        slot = bins.setdefault(key, [0, 0, 0, 0])
        slot[0] += n
        slot[1] += n*r
        slot[2] += n*g
        slot[3] += n*b
    for key in sorted(bins, key=lambda k: (-bins[k][0], k)):
        n, r, g, b = bins[key]
        yield n, (r//n, g//n, b//n)


def luminance(c):
    return (30*c[0]+59*c[1]+11*c[2])//100


def difference(c, d):
    return max(abs(c[0]-d[0]), abs(c[1]-d[1]), abs(c[2]-d[2]))


def spread(c):
    return max(c)-min(c)


def color(c):
    return "#%02X%02X%02X" % c


def union(rows):
    return tuple(fn(row[i] for row in rows) for i, fn in enumerate((min, min, max, max)))


def analyze(path, platform=None, region=None, logo=None, study=False):
    from PIL import Image
    source = read_image(path)
    W, H = source.size

    def mismatch(k):
        return abs(ln((W/H)/(FORMATS[k][0]/FORMATS[k][1])))

    key = platform or min(FORMATS, key=mismatch)
    require(key in FORMATS, f"未知平台 {key}")
    if mismatch(key) > .1:
        log("参考图比例与目标差异较大，请复核文字区与适配比例。")
    source.thumbnail((960, 960), Image.Resampling.LANCZOS)
    w, h = source.size
    require(min(w, h) >= 64, "请提供清晰、完整的封面图")
    canvas = Image.new("RGB", source.size, "white")
    canvas.paste(source, (0, 0), source)

    def shrink(value, field):
        if value is None:
            return None
        x, y, a, b = validate_box([int(v) for v in value.split(",")], (W, H), field)
        return x*w//W, y*h//H, ceil((x+a)*w/W), ceil((y+b)*h/H)

    def pixels(box):
        sx, sy = FORMATS[key][0]/w, FORMATS[key][1]/h
        l, t, r, b = box
        return [round(l*sx), round(t*sy), round(r*sx)-round(l*sx), round(b*sy)-round(t*sy)]

    manual = shrink(region, "--region")
    mark = shrink(logo, "--logo")
    x0, y0, x1, y1 = manual or (0, 0, w, h)
    require(x1-x0 >= 20 and y1-y0 >= 12, "参考文字区域过小")
    px = canvas.load()
    edge = max(3, min(x1-x0, y1-y0)//15)
    border, hist = Counter(), Counter()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if mark and mark[0] <= x < mark[2] and mark[1] <= y < mark[3]:
                continue
            c = px[x, y]
            hist[c] += 1
            if min(x-x0, x1-x, y-y0, y1-y) < edge:
                border[c] += 1
    require(hist, "参考图中无可分析区域")
    bg = next(palette(border or hist))[1]
    light = luminance(bg) < 134
    cutoff = max(80, int((255-luminance(bg) if light else luminance(bg))*.75))

    def contrast(c):
        diff = (luminance(c)-luminance(bg))*(1 if light else -1)
        return diff > cutoff or (diff > 56 and spread(c) > 115 and difference(c, bg) > 160)

    swatches = []
    for _, c in palette(hist):
        if contrast(c) and all(difference(c, t) >= 48 for t in swatches):
            swatches.append(c)
            if len(swatches) == 5:
                break
    require(swatches, "没有可辨识的对比色，请指定 --region 或更换样图")
    selected = {c for c in hist if contrast(c) and any(difference(c, t) < 37 for t in swatches)}
    mask = [bytearray(w+2) for _ in range(h+2)]
    for y in range(y0, y1):
        for x in range(x0, x1):
            if not (mark and mark[0] <= x < mark[2] and mark[1] <= y < mark[3]):
                mask[y][x] = px[x, y] in selected

    def scan(l, r):
        counts = [row[l:r].count(b"\x01\x00")+row[l:r].count(b"\x00\x01") for row in mask[y0:y1]]
        threshold = max(6, min(sorted(counts)[len(counts)*93//100]*32//100, (r-l)//35), (r-l)//85)
        bands = []
        for a, b in spans((y for y, n in enumerate(counts, y0) if n >= threshold), max(1, h//280)):
            height = b-a
            if not max(5, h//55) <= height < h*.4:
                continue
            totals = [sum(row[x] for row in mask[a:b]) for x in range(l, r)]
            columns = (x for x, n in enumerate(totals, l) if n >= max(2, height//9))
            for left, right in spans(columns, max(6, min(height*2//3, w//20))):
                area = (right-left)*height
                if (right-left >= max(height*2, (x1-x0)//7) and sum(counts[a-y0:b-y0])/area > .026
                        and .13 < sum(totals[left-l:right-l])/area < .82):
                    bands.append((left, a, right, b))
        return bands

    def score(group):
        return sum((r-l)*min(b-t, h*.18)*min(4, sum(abs(l-u)<w*.04 or abs(l+r-u-v)<w*.08
                                                      for u, _, v, _ in group)) for l, t, r, b in group)

    def related(a, b):
        gap = max(a[1]-b[3], b[1]-a[3])
        small, large = sorted((a[3]-a[1], b[3]-b[1]))
        overlap = min(a[2], b[2])-max(a[0], b[0])
        align = min(abs(a[0]-b[0]), abs(a[2]-b[2]), abs(a[0]+a[2]-b[0]-b[2])/2)
        return (0 <= gap < large*.78 and small >= large*.36 and align < w*.095
                and overlap > min(a[2]-a[0], b[2]-b[0])*.5)

    bands = scan(x0, x1)
    if not manual and w > h:
        for candidate in (scan(0, w*57//100), scan(w*43//100, w)):
            if score(candidate) > score(bands)*1.08:
                bands = candidate
    require(bands, "无法可靠定位标题。请缩小 --region 至文字块，或人工读取样式。")

    def points(box):
        l, t, r, b = box
        return ((x, y) for y in range(t, b) for x in range(l, r) if mask[y][x])

    def affinity(row):
        total = strong = 0
        for x, y in points(row):
            total += 1
            strong += abs(luminance(px[x, y])-luminance(bg)) > 114
        ht = row[3]-row[1]
        size = min(ht, h*.14)*(row[2]-row[0])
        return (size*(1+3*sum(related(row, b) for b in bands))*(.12 if ht>h*.22 and len(bands)>1 else 1)
                * (.06+strong/max(1, total)))

    main = [max(bands, key=affinity)]
    dominant = main[0]
    height = dominant[3]-dominant[1]
    for _ in range(5):
        more = [row for row in bands if row not in main and height*.34 <= row[3]-row[1] < height*2
                and any(related(row, other) for other in main)]
        if not more:
            break
        main += more
    l, t, r, b = union(main)
    text = manual or (max(0, l-.012*w), max(0, t-.018*h), min(w, r+.012*w), min(h, b+.018*h))
    mid = (text[0]+text[2])/2
    align = "center" if abs(mid-w/2) < w*.07 else "left" if mid < w/2 else "right"
    density, headline, caption = [], Counter(), Counter()
    for row in main:
        small = row[3]-row[1] < height*.65 and row[1] < dominant[1]
        edges = count = 0
        for x, y in points(row):
            (caption if small else headline)[px[x, y]] += 1
            count += 1
            edges += 4-mask[y][x-1]-mask[y][x+1]-mask[y-1][x]-mask[y+1][x]
        if edges and not small:
            density.append(2*count/edges/(row[3]-row[1]))
    require(headline and density, "标题像素不足，请换图")
    colors = list(palette(headline))
    amount, title = colors[0]
    if spread(title) > 65:
        title = next((c for n, c in colors if n > amount/6 and spread(c) < 38), title)
    result = {"background": color(bg), "title": color(title),
              "subtitle": color(next(palette(caption), (0, title))[1])}
    for n, c in colors:
        if n > max(12, amount/32) and difference(c, title) > 78 and spread(c) > 65:
            result["keyword"] = color(c)
            break
    if study:
        lines = []
        for band in sorted(bands if manual else main, key=lambda rect: rect[1]):
            if lines and band[1] < lines[-1][3]:
                lines[-1] = union((lines[-1], band))
            else:
                lines.append(band)
        heights = sorted(row[3]-row[1] for row in lines)
        measures = [{"box": pixels(row), "ink": color(next(palette(Counter(px[p] for p in points(row))))[1])}
                    for row in lines]
        return dict(platform=key, rows=measures, palette=result,
                    largestToLowerMedian=round(heights[-1]/heights[(len(heights)-1)//2], 2),
                    region=pixels(text), widthFraction=round((text[2]-text[0])/w, 2),
                    verticalCenter=round((text[1]+text[3])/(2*h), 2))
    ratio = sorted(density)[len(density)//2]
    weight = "Semibold" if ratio > .077 else "Medium" if ratio > .048 else "Regular"
    fonts = Fonts()
    guess = fonts.pick(["PingFangSC-"+weight, "SourceHanSansCN-"+weight, "NotoSansCJKsc-"+weight,
                        "MicrosoftYaHei" if weight == "Regular" else "MicrosoftYaHei-Bold"], "标题")
    layout = {"align": align, "textBox": pixels(text)}
    if mark:
        layout["logoBox"] = pixels(mark)
    log(key, "标题区域", pixels(text), "估计字重", weight, "。请对照样图核对，不能据此确认原字体。")
    patch = dict(version=2, colors=result, layouts={key: layout})
    if guess:
        patch["fonts"] = dict(title=guess, keyword=guess)
    return patch


def command(args):
    parser = argparse.ArgumentParser(description="分析参考封面的排版和配色")
    parser.add_argument("path", type=Path)
    parser.add_argument("--study", action="store_true")
    parser.add_argument("--region")
    parser.add_argument("--logo")
    parser.add_argument("--platform", choices=FORMATS)
    # argparse can treat a negative x coordinate as a second option.
    tokens = iter(args)
    parsed = [a+"="+next(tokens, "") if a in ("--region", "--logo") else a for a in tokens]
    print(dump(analyze(**vars(parser.parse_args(parsed)))))


def cli(args):
    return guarded(command, args)


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
