"""records.json -> 검색엔진용 정적 페이지 (site/area/*.html) + site/sitemap.xml

사용법: python3 pages.py   (process.py 다음에 실행)
- 시·군·구마다 한 페이지, 시·도마다 한 페이지, 전체 목록 페이지(area/index.html)를 만든다.
- 공개기한이 지난 기록은 넣지 않는다. (지도 화면에서는 '기한 만료'로 계속 보인다)
- 자바스크립트 없이 읽히는 HTML이라 검색 로봇이 내용을 그대로 읽는다.
"""
import collections, datetime, html, json, pathlib, re, shutil, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "area"
BASE = "https://bapmukja.github.io/bapmukja/"
CONTACT = "sillart46@gmail.com"

e = html.escape


def dot(d):
    return (d or "").replace("-", ".")


def slug(*parts):
    return "-".join(p.replace(" ", "_") for p in parts if p)


def url(path):
    return BASE + urllib.parse.quote(path)


CSS = """
:root{--paper:#fff;--ink:#141414;--ink2:#4a4a4a;--hair:#d9d9d6;--wash:#f2f2ef;--seal:#c8281e;--blue:#1f4fbf}
@media (prefers-color-scheme:dark){:root{--paper:#121212;--ink:#f1f0ec;--ink2:#b4b3ae;--hair:#343432;--wash:#1c1c1b}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 "IBM Plex Sans KR",system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:20px 16px 48px}a{color:inherit}
.top{display:flex;gap:12px;align-items:center;border-bottom:3px solid var(--ink);padding-bottom:10px;margin-bottom:18px}
.top a.brand{font:400 1.5rem/1 "Black Han Sans",sans-serif;text-decoration:none}
nav.crumb{font-size:.85rem;color:var(--ink2);margin-bottom:8px}
h1{font:400 clamp(1.6rem,5vw,2.2rem)/1.2 "Black Han Sans",sans-serif;margin:0 0 10px}
h2{font:400 1.25rem/1.3 "Black Han Sans",sans-serif;margin:28px 0 10px}
.lead{color:var(--ink2);margin:0 0 16px}.lead b{color:var(--ink)}
.go{display:inline-block;background:var(--seal);color:#fff;text-decoration:none;font-weight:700;padding:10px 16px;margin:4px 0 8px}
ul.recs{list-style:none;padding:0;margin:0;border-top:2px solid var(--ink)}
ul.recs li{border-bottom:1px solid var(--hair);padding:12px 0}
.rt{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.rt b{font-size:1.05rem}
.st{font-size:.75rem;font-weight:700;border:2px solid;padding:0 5px}.st.org{color:var(--seal)}.st.hyg{color:var(--blue)}
.d{margin-left:auto;font-family:"IBM Plex Mono",monospace;font-size:.85rem;color:var(--ink2)}
.v{margin:4px 0}.m{font-size:.82rem;color:var(--ink2)}
.links{columns:3 180px;padding:0;list-style:none}.links li{padding:3px 0}
.note{font-size:.82rem;color:var(--ink2);background:var(--wash);padding:12px 14px;margin-top:28px}
"""
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=IBM+Plex+Sans+KR:wght@400;700&family=IBM+Plex+Mono:wght@500&display=swap">'

NOTE = f"""<div class="note">이 페이지는 식품의약품안전처(식품안전나라 행정처분 공개)와 국립농산물품질관리원(원산지 위반 공표)이 공개한 자료를 옮긴 것입니다.
처분 당시의 기록이며, 현재 영업 상태나 위생 수준을 뜻하지 않습니다. 공개기한이 지난 기록은 이 페이지에 싣지 않습니다.
사실과 다르거나 정정·삭제가 필요하면 <a href="mailto:{CONTACT}">{CONTACT}</a>로 알려 주세요.</div>"""


def page(path, title, desc, body, depth=1):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url(path)}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{BASE}og.png"><meta property="og:url" content="{url(path)}"><meta name="twitter:card" content="summary_large_image">
{FONTS}<style>{CSS}</style></head><body><main>
<div class="top"><a class="brand" href="{up}">먹기 전에 지도</a></div>
{body}
{NOTE}
</main></body></html>
"""


def rec_li(r):
    cat = "hyg" if r["category"] == "위생·안전" else "org"
    what = (r["item"] + " · " if r["item"] else "") + r["violation"]
    meta = " · ".join(x for x in [r["address"], r["disposition"], r["agency"], "공개기한 " + dot(r["publicUntil"]) if r["publicUntil"] else ""] if x)
    return (f'<li><div class="rt"><span class="st {cat}">{"위생" if cat == "hyg" else "원산지"}</span><b>{e(r["name"])}</b>'
            f'<span class="d">{dot(r["decisionDate"])}</span></div><div class="v">{e(what)}</div>'
            f'<div class="m">{e(meta)} · 출처 <a href="{e(r["sourceUrl"])}" rel="nofollow">{e(r["source"])}</a></div></li>')


def summary(rs):
    org = sum(r["category"] == "원산지·표시" for r in rs)
    items = collections.Counter(i for r in rs for i in re.split(r"[,·]", r["item"] or "") if i.strip()).most_common(3)
    top = ", ".join(f"{i}({n}건)" for i, n in items)
    s = f"원산지·표시 위반 <b>{org}</b>건, 위생·안전 위반 <b>{len(rs) - org}</b>건"
    return s + (f". 많이 적발된 품목은 {e(top)}입니다." if top else ".")


def main():
    today = datetime.date.today().isoformat()
    recs = [r for r in json.loads((SITE / "data" / "records.json").read_text("utf-8")) if not r.get("expired")]
    recs.sort(key=lambda r: r["decisionDate"] or "", reverse=True)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    by_sido = collections.defaultdict(list)
    by_sgg = collections.defaultdict(list)
    for r in recs:
        if not r["sido"]:
            continue
        by_sido[r["sido"]].append(r)
        if r["sigungu"]:
            by_sgg[(r["sido"], r["sigungu"])].append(r)
    pages = ["", "area/"]
    stamp = f"{dot(today)} 기준"

    for (sido, sgg), rs in by_sgg.items():
        name = sgg.split()[-1] if sgg else sido
        p = f"area/{slug(sido, sgg)}.html"
        title = f"{sgg} 원산지·위생 위반 업소 {len(rs)}건 ({sido}) | 먹기 전에 지도"
        desc = f"{sido} {sgg}의 원산지 거짓표시·식품위생법 위반 행정처분 업소 {len(rs)}건. 처분일, 위반 품목, 처분 기관과 공개기한을 정리했습니다. {stamp}."
        body = (f'<nav class="crumb"><a href="index.html">전국</a> › <a href="{e(slug(sido))}.html">{e(sido)}</a> › {e(sgg)}</nav>'
                f"<h1>{e(sgg)} 원산지·위생 위반 업소</h1>"
                f'<p class="lead">{e(sido)} {e(sgg)}에서 공개 중인 행정처분 기록 <b>{len(rs)}</b>건 ({stamp}). {summary(rs)}</p>'
                f'<a class="go" href="../?q={urllib.parse.quote(sgg)}">지도에서 {e(name)} 보기</a>'
                f'<h2>공개 중인 처분 기록</h2><ul class="recs">{"".join(rec_li(r) for r in rs)}</ul>')
        (SITE / p).write_text(page(p, title, desc, body), "utf-8")
        pages.append(p)

    for sido, rs in by_sido.items():
        p = f"area/{slug(sido)}.html"
        sggs = sorted(((s, len(v)) for (d, s), v in by_sgg.items() if d == sido), key=lambda x: x[0])
        title = f"{sido} 원산지·위생 위반 업소 {len(rs)}건 | 먹기 전에 지도"
        desc = f"{sido}의 원산지 거짓표시·식품위생법 위반 행정처분 업소를 시·군·구별로 정리했습니다. {stamp}."
        links = "".join(f'<li><a href="{e(slug(sido, s))}.html">{e(s)}</a> {n}건</li>' for s, n in sggs)
        body = (f'<nav class="crumb"><a href="index.html">전국</a> › {e(sido)}</nav>'
                f"<h1>{e(sido)} 원산지·위생 위반 업소</h1>"
                f'<p class="lead">{e(sido)}에서 공개 중인 행정처분 기록 <b>{len(rs)}</b>건 ({stamp}). {summary(rs)}</p>'
                f'<a class="go" href="../?q={urllib.parse.quote(sido)}">지도에서 {e(sido)} 보기</a>'
                + (f'<h2>시·군·구별</h2><ul class="links">{links}</ul>' if sggs else "")
                + f'<h2>최근 처분 기록</h2><ul class="recs">{"".join(rec_li(r) for r in rs[:30])}</ul>')
        (SITE / p).write_text(page(p, title, desc, body), "utf-8")
        pages.append(p)

    sidos = sorted(by_sido.items(), key=lambda x: -len(x[1]))
    body = ("<h1>전국 원산지·위생 위반 업소 조회</h1>"
            f'<p class="lead">식품위생법·축산물 위생관리법 위반으로 행정처분을 받은 업소와, 농수산물 원산지표시법 위반(원산지 거짓표시)으로 공표된 업소를 지역별로 모았습니다. '
            f'지금 공개 중인 기록은 <b>{len(recs)}</b>건입니다 ({stamp}). {summary(recs)}</p>'
            '<a class="go" href="../">지도에서 내 주변·시장 확인하기</a>'
            '<h2>시·도별</h2><ul class="links">'
            + "".join(f'<li><a href="{e(slug(s))}.html">{e(s)}</a> {len(v)}건</li>' for s, v in sidos) + "</ul>"
            "<h2>어떤 기록인가요?</h2>"
            "<p>식품의약품안전처는 식품위생법 등을 어겨 영업정지·과징금·과태료 같은 처분을 받은 업소를 식품안전나라에 공개합니다. "
            "국립농산물품질관리원은 원산지를 거짓으로 표시하거나 표시하지 않아 처분받은 업소를 공표합니다. 원산지 거짓표시 공표는 처분일로부터 1년간 공개됩니다.</p>"
            "<p>이 사이트는 흩어진 공개 자료를 매일 모아, 시장 이름이나 내 위치로 주변 기록을 바로 찾을 수 있게 지도로 보여 줍니다.</p>")
    (OUT / "index.html").write_text(page("area/", f"전국 원산지·위생 위반 업소 조회 ({len(recs)}건) | 먹기 전에 지도",
                                         f"식품위생법 위반 행정처분 업소와 원산지 거짓표시 공표 업소를 시·도, 시·군·구별로 확인하세요. {stamp}.", body), "utf-8")

    sm = "".join(f"<url><loc>{e(url(p))}</loc><lastmod>{today}</lastmod></url>\n" for p in pages)
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + sm + "</urlset>\n", "utf-8")
    print(f"지역 페이지 {len(pages) - 2}개, sitemap {len(pages)}개 주소")


if __name__ == "__main__":
    main()
