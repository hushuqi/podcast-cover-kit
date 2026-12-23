"""macOS integration tests. Run python3 tests/smoke.py. No private fixtures or dependencies."""
import json
import os
from pathlib import Path
import sys
import struct
import subprocess
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
formats = dict(square=(1500, 1500), bili=(1280, 720), channels=(1280, 1600), wechat=(900, 383))
presets = ["科技杂志", "新闻纪实", "趣味插画", "视频播客", "极简高级", "电影海报"]


def put(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def run(*args, reject=None):
    if use_python and args[0] in (export, analyze):
        args = [sys.executable, root/"scripts"/(args[0].name + ".py"), *args[1:]]
    p = subprocess.run(args, cwd=wd, env=env, capture_output=True, text=True, timeout=90)
    if reject:
        assert p.returncode == 1 and reject in p.stderr, (args, p.returncode, p.stderr)
    else:
        assert p.returncode == 0, (args, p.stderr)
    return p.stdout


def one(**extra):
    return dict(prefix="样例", single=True, covers={"bili": {"solid": True, "omitLogo": True}},
                title="AI 正在如何重写互联网公司的用人逻辑？", subtitle="从马斯克裁员到微博瘦身",
                keywords=["用人逻辑？"], **extra)


def plan(**fields):
    return json.loads(run(export, "--plan", put(job, fields)))


def fail_job(data, why):
    run(export, put(job, data), "invalid", reject=why)
    assert not (wd / "invalid").exists()


use_python = "--python" in sys.argv
with TemporaryDirectory() as temp:
    wd = Path(temp)
    env = dict(os.environ, PODCAST_COVER_PROFILES=str(wd / "profiles"))
    env.pop("PODCAST_COVER_HOME",None)
    export, analyze, job = wd / "export", wd / "analyze", wd / "job.json"
    for tool in (() if use_python else (export, analyze)):
        run("swiftc", root / "scripts" / (tool.name + ".swift"), "-o", tool)
    assert "PingFangSC-Medium" in run(export, "--fonts", "pingfang")
    assert all(p in run(export, "--presets") for p in presets)
    for idx, preset in enumerate(presets):
        p = plan(**one(style={"preset": preset}))
        assert p["fonts"]["title"] == p["fonts"]["keyword"]
        assert all(name not in {"PingFangSC-Regular","PingFangSC-Medium","STSongti-SC-Bold","STHeitiSC-Medium"}
                   for name in p["fonts"].values())
        if p["fonts"]["title"] == "PingFangSC-Semibold":
            assert p["stroke"] >= 1.5
        if p["fonts"]["subtitle"] == "PingFangSC-Semibold":
            assert p["subtitleStroke"] >= 1.0
        assert p["preset"] == preset and set(p["layouts"]) == set(formats)
        run(export, put(job, one(style={"preset": preset})), "example" + str(idx))
    designs = [plan(**one(choice=i)) for i in range(1,7)]
    news = designs[1]["layouts"]["square"]
    x, y, w, h = news["logoBox"]
    assert x * 2 + w == 1500 and news["textBox"][1] - (y + h) >= 60
    tight = {"02": {"layouts": {"square": {"textBox": [212, 40, 1076, 644]}}}}
    moved = plan(choice=2, panelStyles=tight)["layouts"]["square"]
    assert moved["textBox"] == [212, y + h + 60, 1076, 644]
    assert plan(**one(choice=1, panelStyles=tight)) == designs[0]
    tight["02"]["layouts"]["square"] = {"textBox": [300, 50, 1100, 600], "logoBox": [40, 42, 150, 130]}
    split = plan(choice=2, panelStyles=tight)["layouts"]["square"]
    assert split["textBox"] == [300, 50, 1100, 600]
    print("OK    02 masthead clearance and preservation of separate layouts")
    assert len({p["fonts"]["title"] for p in designs})==1
    assert len({p["colors"]["keyword"] for p in designs})>=4
    assert all(1 < p["focusScale"] <= 3 for p in designs)
    print("OK    six layouts, consistent family, role coverage and different scales")
    square_job = one(choice=1)
    square_job["covers"]={"square":{"omitLogo": True,"solid":True}}
    raw = run(export,put(job,square_job),"focus")
    assert " / 用人逻辑？" in raw and "强调行 0，" not in raw
    assert "强调行 0，" in run(export,put(job,dict(square_job,style={"focusScale":1})),"flat")
    assert next((wd/"flat").glob("*.png")).read_bytes()!=next((wd/"focus").glob("*.png")).read_bytes()
    for k in ["用人逻辑","用人逻辑？"]:
        q=dict(square_job,keywords=[k])
        assert " / 用人逻辑？" in run(export,put(job,q),"punct-"+str(len(k)))
    manual = dict(square_job,panelLines={"01":["AI 正在如何重写","互联网公司的用人逻辑？"]})
    assert "重写 / 互联网公司" in run(export,put(job,manual),"manual")
    emphasis={"01":["AI 正在如何重写"],"02":["用人逻辑？"]}
    patches={"01":{"focusScale":1.7,"colors":{"keyword":"#BEDD12"}}}
    temp = dict(square_job,panelKeywords=emphasis,panelStyles=patches)
    assert plan(**temp)["colors"]["keyword"]=="#BEDD12"
    assert plan(**dict(temp,choice=2))["colors"]["keyword"]!="#BEDD12"
    assert "AI 正在如何重写 / 互联网公司" in run(export,put(job,temp),"head")
    run(export,"--preview",job,"six.png")
    run(export,"--save-style",job,"numbers.json")
    assert all(v not in (wd/"numbers.json").read_text() for v in ["逻辑","重写","马斯克","panelKeywords","panelLines"])
    fail_job(dict(temp,panelLines={"01":["缺少原文"]}),"逐行拼接")
    fail_job(dict(temp,panelStyles={"07":{}}),"01 到 06")
    fail_job(dict(temp,panelStyles={"01":{"focusScale":30}}),"focusScale")
    fail_job(dict(temp,panelStyles={"01":{"typo":True}}),"未知样式字段")
    old = dict(designs[0])
    old.pop("focusScale")
    put(wd/"old.json",old)
    assert plan(profile="old.json")==old
    metrics = json.loads(run(analyze,"--study",next((wd/"focus").glob("*.png")),"--region","55,926,1430,561"))
    assert len(metrics["rows"])>=2 and metrics["platform"]=="square"
    assert metrics["largestToLowerMedian"]>1 and metrics["verticalCenter"]>0.5
    assert not any(name in json.dumps(metrics,ensure_ascii=False) for name in ["逻辑","重写","马斯克",str(wd)])
    print("OK    measured typography, accent placement, manual breaks, panel isolation and legacy profiles")
    custom = {"preset": presets[0],
              "fonts": {"title":"PingFangSC-Semibold", "keyword":"PingFangSC-Medium",
                        "subtitle":"PingFangSC-Regular"},
              "layouts": {"bili":{"logoBox":[1050,40,99,99],"align":"left"}}}
    run(export, "--save-style", put(job, one(show="节目甲", style=custom)))
    run(export, "--save-style", put(job, {"show":"节目乙","style":{"preset": presets[1]}}))
    first = wd / "profiles" / "节目甲.json"
    original = first.read_text()
    assert set(json.loads(original)) == {"version","preset","colors","fonts","layouts","direction","focusScale"}
    assert "马斯克" not in original and str(wd) not in original
    assert plan(show="节目甲") == json.loads(original)
    assert plan(show="节目乙")["preset"] == presets[1]
    assert plan(show="节目甲",style={"preset":presets[2]})["colors"] == plan(style={"preset":presets[2]})["colors"]
    run(export, "--save-style", put(job, {"show":"节目甲"}), reject="不会覆盖")
    assert first.read_text() == original
    print("OK    two independent show profiles and safe updates")
    data = one(show="节目甲")
    data["single"] = False
    data["covers"] = {key: {"solid":True,"omitLogo":True} for key in formats}
    text = run(export, put(job, data), "full")
    assert text.count("用人逻辑？")==4
    out = list((wd/"full").glob("*.png"))
    assert len(out)==4
    assert {struct.unpack(">II", f.read_bytes()[16:24]) for f in out} == set(formats.values())
    run(export, job, "full", reject="文件已存在")
    # Move the style data, then render a new job without the originals or a local show lookup.
    copy = wd/"share"/"team.json"
    copy.parent.mkdir()
    first.rename(copy)
    run(export, put(job, one(profile="share/team.json")), "repeat")
    bili = next((wd/"full").glob("*1280x720.png"))
    assert bili.read_bytes() == (wd/"repeat"/bili.name).read_bytes()
    for role in ("title", "subtitle", "keyword"):
        run(export, put(job, one(profile="share/team.json", style={"fonts":{role:"STSongti-SC-Black"}})), role)
        assert bili.read_bytes() != (wd/role/bili.name).read_bytes()
    print("OK    exact dimensions, intact keyword, repeatable layout and three independent typefaces")
    patch = json.loads(run(analyze, bili))
    assert set(patch["layouts"]) == {"bili"} and patch["layouts"]["bili"]["align"]=="left"
    assert patch["fonts"]["title"].startswith("PingFangSC-")
    for k in ["background","title","keyword"]:
        a,b=patch["colors"][k],json.loads(original)["colors"][k]
        assert max(abs(int(a[i:i+2],16)-int(b[i:i+2],16)) for i in (1,3,5))<19, (a,b)
    put(wd/"ref.json",patch)
    ref = plan(profile="share/team.json",reference="ref.json",style={"fonts":{"keyword":"PingFangSC-Regular"}})
    assert ref["fonts"]["keyword"] == "PingFangSC-Regular" and ref["layouts"]["bili"]["logoBox"] == [1050,40,99,99]
    assert ref["layouts"]["bili"]["textBox"] == patch["layouts"]["bili"]["textBox"]
    run(export,put(job,one(reference="ref.json")), "with-ref")
    patch=json.loads(run(analyze, bili, "--region","60,182,645,455","--logo","1050,40,99,99"))
    assert abs(patch["layouts"]["bili"]["logoBox"][0]-1050)<=2
    run(analyze,bili,"--region","-10,40,560,300",reject="越界")
    print("OK    reference image, palette, box, explicit overrides and re-render")
    # Check the first run, choosing by number and storing only explicitly selected data.
    def status(**fields):
        return json.loads(run(export, "--status", put(job, fields)))

    assert status(show="新节目")["next"]=="preview"
    assert status(show="节目乙")["next"]=="render"
    assert status(title="AI 如何改变互联网？")["recommended"] == 1
    assert status(title="电影的故事", recommendation=3, choice="07")["selected"] == "趣味插画"
    for response in [3, "03", "第 3 个", "第三个", "我喜欢第3个", "趣味插画风"]:
        assert plan(choice=response)["preset"] == "趣味插画"
    assert plan(title="新闻调查",choice="帮我选")["preset"] == "新闻纪实"
    assert plan(choice="自动",recommendation=5)["preset"] == "极简高级"
    fail_job(one(choice="第九个"), "请选择")
    a = one(show="A节目")
    run(export,"--preview",put(job,a),"proof.png")
    proof=(wd/"proof.png").read_bytes()
    assert struct.unpack(">II",proof[16:24])==(1280,2263)
    assert not status(show=a["show"])["hasStyle"]
    run(export,"--preview",put(job,{"show":"A节目","title":"再次更换标题"}),"other.png")
    assert (wd/"other.png").read_bytes()!=proof
    run(export,"--preview",job,"proof.png",reject="预览无法写入")
    print("OK    type-only proof, short replies and the automatic choice")
    # Reuse synthetic exports as image inputs. No real brand, text or episode fixtures ship with the kit.
    a.update(topic="人员去留", visualIdea="机械爪拎走职员")
    brief = run(export,"--brief",put(job,a))
    assert all(t in brief for t in [a["topic"],a["title"],a["subtitle"],a["visualIdea"],*presets])
    assert str(wd) not in brief
    comic = run(export,"--brief",job,"03")
    assert "1:1" in comic and presets[2] in comic and presets[1] not in comic
    run(export,"--brief",job,"08",reject="单张底图编号")
    fruit = run(export,"--brief",put(job,dict(title="水果怎么吃",visualIdea="草莓跳上跷跷板")),"03")
    assert "草莓" in fruit and "机械爪" not in fruit and "马斯克" not in fruit
    square = next((wd/"full").glob("*1500x1500.png"))
    panels = {f"{i:02}": str(square) for i in range(1,7)}
    run(export,"--preview",put(job,dict(a,previewArt=panels)),"panels.png")
    assert (wd/"panels.png").read_bytes()!=proof
    run(export,"--preview",put(job,dict(a,previewSheet=str(bili))),"x.png",reject="两列三行")
    run(export,"--preview",put(job,dict(a,previewArt={"03":str(square)})),"x.png",reject="六张本期方图")
    run(export,"--preview",put(job,dict(a,previewArt=dict(panels,**{"03":str(bili)}))),"x.png",reject="正方形底图")
    run(export,"--preview",put(job,dict(a,previewArt={"07":str(square)})),"x.png",reject="01 到 06")
    # Produce a 2:3 fixture by padding a square with system tools.
    sheet = wd/"temporary-sheet.png"
    run("/usr/bin/sips","--padToHeightWidth","2250","1500",square,"--out",sheet)
    a.update(previewSheet=sheet.name)
    run(export,"--preview",put(job,a),"grid.png")
    a.update(previewArt={"03":str(square)})
    run(export,"--preview",put(job,a),"new-panel.png")
    assert (wd/"new-panel.png").read_bytes() != (wd/"grid.png").read_bytes()
    assert not (wd/"x.png").exists()
    print("OK    episode briefs, alternate subject, six private panels, sheet replacement and invalid inputs")
    # Give each show a separate unedited sample as its original logo.
    brand=wd/"local-logo.png"
    brand.write_bytes(bili.read_bytes())
    a.update(choice="我喜欢第3个",logo=brand.name)
    a["covers"]={key:{"solid":True} for key in formats}
    a.pop("single")
    run(export,put(job,a),"before")
    run(export,"--remember",job,"--with-logo")
    originalStyle=plan(show=a["show"])
    assert originalStyle["preset"]==presets[2]
    memory=wd/".podcast-cover-kit"
    stored=memory/"A节目.json"
    assert not (wd/"profiles"/".podcast-cover-kit").exists()
    import base64
    archive=json.loads(stored.read_text())
    assert set(archive)=={"style","show","logo"} and base64.b64decode(archive["logo"])==brand.read_bytes()
    assert not any(s in stored.read_text() for s in ["用人逻辑","马斯克",str(wd),brand.name,sheet.name,a["topic"],a["visualIdea"]])
    assert not stored.stat().st_mode & 0o077
    shared=wd/"style-only.json"
    run(export,"--save-style",put(job,{"show":"A节目"}),shared)
    assert json.loads(shared.read_text()) == originalStyle
    brand.unlink()
    a.pop("choice")
    a.pop("logo")
    # A new episode folder using the same show must resolve the stored original and layout.
    sub=wd/"episodes"/"two"
    sub.mkdir(parents=True)
    record=status(show="《A节目》")
    assert record["hasSavedLogo"] and record["hasStyle"] and record["next"]=="render"
    run(export,put(sub/"next.json",a),"after")
    assert all((wd/"after"/p.name).read_bytes()==p.read_bytes() for p in (wd/"before").glob("*.png"))
    assert len(list((wd/"after").glob("*.png")))==4
    b={"show":"B节目","choice":"06","logo":str(wd/"example2"/bili.name)}
    run(export,"--remember",put(job,b))
    assert not status(show="B节目")["hasSavedLogo"]
    run(export,"--remember",put(job,b),"--with-logo")
    assert status(show="B节目")["hasSavedLogo"]
    run(export,"--remember-logo",put(job,b))
    assert plan(show="B节目")["preset"]==presets[5] and plan(show="A节目")==originalStyle
    assert json.loads((memory/"B节目.json").read_text())["logo"]!=archive["logo"]
    assert not status(show="C节目")["hasSavedLogo"]
    run(export,"--remember-logo",put(job,{"show":"C节目","logo":b["logo"]}))
    assert status(show="C节目")["next"]=="preview"
    assert not status(show="C节目")["hasStyle"]
    print("OK    opt-in, detached originals, cross-episode reuse, brand isolation, private and team data")
    before=stored.read_bytes()
    assert plan(show="A节目",adjustment="字体再粗一点")["stroke"]>0
    assert plan(show="A节目",adjustment="活泼一点")["colors"]!=originalStyle["colors"]
    assert plan(show="A节目",adjustment="更有杂志感")["fonts"]==originalStyle["fonts"]
    assert plan(show="A节目",adjustment="更有杂志感")["direction"]!=originalStyle["direction"]
    run(export,put(job,dict(a,adjustment="再粗一点")),"bold")
    assert (wd/"before"/bili.name).read_bytes() != (wd/"bold"/bili.name).read_bytes()
    run(export,put(job,dict(a,logo=b["logo"])),"temporary")
    assert (wd/"before"/bili.name).read_bytes() != (wd/"temporary"/bili.name).read_bytes()
    assert before==stored.read_bytes()
    run(export,"--remember",put(job,dict(a,choice="01")),reject="已有节目档案")
    run(export,"--remember",job,"--replace")
    assert plan(show="A节目")["preset"]==presets[0]
    assert json.loads(stored.read_text())["logo"]==archive["logo"]
    assert before in [f.read_bytes() for f in (memory/"backups").glob("*.json")]
    assert plan(reference=str(bili))["colors"]==ref["colors"]
    run(export,"--remember-logo",put(job,{"show":"A节目","logo":b["logo"]}),reject="已有节目档案")
    run(export,"--remember-logo",job,"--replace")
    assert plan(show="A节目")["preset"]==presets[0]
    run(export,"--remember-logo",put(job,{"show":"A节目","logo":str(first)}),reject="无法读取")
    print("OK    typography edits, original image reference, temporary changes, backup and controlled replacement")
    legacy = {"prefix":"旧版","single":True,"logo":str(bili),
              "covers":{"bili":{"file":str(bili),"photos":[{"file":str(bili),"box":[770,210,450,300]}]}}}
    assert "(32,59)" in run(export,put(job,legacy),"legacy")
    fail_job(one(style={"preset":"随便"}),"未知风格")
    fail_job(one(style={"fonts":{"title":"Missing-Font-Test"}}),"缺少字体")
    fail_job(one(style={"fonts":{"title":"Menlo-Bold"}}),"不能原样显示")
    fail_job(one(style={"colors":{"keyword":"pink"}}),"颜色必须")
    fail_job(one(style={"subtitleStroke":9}),"副标题加粗值")
    fail_job(one(style={"layouts":{"bili":{"textBox":[1,1,5000,12]}}}),"越界")
    fail_job(one(profile="missing.json"),"读取")
    fail_job(one(show="../不合法"),"节目名")
    bad = one()
    bad["covers"]["bili"]["lines"]=["漏字"]
    fail_job(bad,"逐行拼接")
    bad = one()
    bad["covers"]["bili"].update(omitLogo=False,box=[65,220,80,80])
    fail_job(bad,"相交")
    fail_job(dict(legacy,logo=None),"缺少 Logo")
    legacy["covers"]["bili"]["file"]=str(next((wd/"full").glob("*1500x1500.png")))
    fail_job(legacy,"比例偏差")
    print("OK    legacy art, photo and logo composition, validation and rejection paths")
