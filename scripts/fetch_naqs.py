"""농관원 원산지·축산물이력 위반 공표(전국) 수집 -> raw/naqs_YYYYMMDD.json

사용법: python3 fetch_naqs.py
공표기간은 처분일로부터 12개월이라 매일 돌려서 쌓아야 과거 기록이 남는다.
대표자 성명은 저장하지 않는다.
"""
import datetime, html, json, pathlib, re, time, urllib.parse, urllib.request

URL = "https://www.naqs.go.kr/hp/jsp/falsdisp/violatorPublic4NAQS.jsp"
ROOT = pathlib.Path(__file__).resolve().parent.parent
COLS = ["no", "work", "industry", "name", "_ceo", "address", "item", "violation", "date", "disposition", "agency", "correction"]

def page(n):
    # 한 번에 최대 5000건까지 받는다 (공표 12개월치는 보통 1~2천 건)
    data = urllib.parse.urlencode({"page_cnt": n, "page_cnt_star": (n - 1) * 5000 + 1, "page_cnt_end": n * 5000,
                                   "sd_cd": "", "sgg_cd": "", "work_div": "", "large_cd": "", "bs_cd": "",
                                   "comp_nm": "", "sItem_nm": "", "lawd_cd": ""}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request(URL, data=data, headers={"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "ignore")
        except Exception:
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"page {n} failed")

def rows(t):
    body = t[t.find("<tbody"):t.find("</tbody>")]
    for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        tds = [html.unescape(re.sub(r"<[^>]+>", "", td)).replace("\xa0", " ").strip()
               for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) == len(COLS):
            r = dict(zip(COLS, tds)); r.pop("_ceo")
            r = {k: re.sub(r"\s+", " ", v) for k, v in r.items()}
            yield r

def main():
    out, n = [], 1
    while True:
        got = list(rows(page(n)))
        if not got:
            break
        out += got
        if len(got) < 5000:
            break
        n += 1
        time.sleep(0.5)
    day = datetime.date.today().strftime("%Y%m%d")
    p = ROOT / "raw" / f"naqs_{day}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8")
    print(f"{len(out)}건 저장 -> {p}")

if __name__ == "__main__":
    main()
