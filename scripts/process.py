"""원본 자료 -> site/data/records.json (전국, 위생·원산지 위반만)

사용법: python3 process.py
- raw/ 폴더의 최신 I0470_*.csv.gz (식품안전나라 행정처분결과)와 naqs_*.json (농관원 원산지 위반 공표)를 읽는다.
- 기존 records.json 과 합쳐 누적한다. 공개기한이 지나 원본에서 빠진 기록도 남기고 expired 로 표시한다.
- 폐업 정리 같은 행정 기록, 청소년 주류·유흥·영업장 외 영업·신고/시설 위반은 제외한다.
- 대표자명, 전화번호는 저장하지 않는다.
"""
import csv, datetime, glob, gzip, hashlib, io, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
OUT = ROOT / "site" / "data" / "records.json"
GEO = ROOT / "data" / "geocode.json"

MFDS_URL = "https://www.foodsafetykorea.go.kr/api/openApiInfo.do?menu_grp=MENU_GRP31&menu_no=661&show_cnt=10&start_idx=1&svc_no=I0470"
NAQS_URL = "https://www.naqs.go.kr/hp/jsp/falsdisp/violatorPublic4NAQS.jsp"

ADMIN = re.compile(r"멸실|철거|폐업|사업자등록.{0,8}말소|소재.{0,4}불명|시설 없이|영업.{0,6}하지 아니|미영업|휴업|철수|직권.{0,3}말소|직권취소")
EXCLUDE = re.compile(r"영업정지.{0,8}(기간|중)|청소년|유흥|노래|반주|춤|성매매|도박|사행|풍기|영업장.{0,2}외|옥외|고정 구조물|"
                     r"시설기준|위생교육|변경신고|신고를 하지|사무소|영업소.{0,6}존재|^영업소\s*폐쇄$|^영업장 폐쇄$|허가취소 또는")
HYGIENE_TXT = re.compile(r"이물|대장균|세균|규격|부적합|소비기한|유통기한|부패|변질|위해|비위생|자가품질|검사|수입신고")
HYGIENE_LAW = re.compile(r"식품위생법 제(4|5|6|7|31)조|축산물 위생관리법 제(4|12|33)조|수입식품안전관리 특별법 제20조")
LABEL = re.compile(r"원산지|표시|광고|한글")


def d8(s):
    s = (s or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if re.fullmatch(r"\d{8}", s) else None


def region(addr):
    parts = addr.split()
    sido = parts[0] if parts else ""
    sgg = []
    for p in parts[1:3]:
        if re.search(r"(시|군|구)$", p):
            sgg.append(p)
        else:
            break
    return sido, " ".join(sgg)


SURNAMES = set("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예봉경사부황")


def mask_person(name):
    """개인·노점상 기록에서 사람 이름으로 보이는 부분을 가린다 (예: 임학순 -> 임O순)."""
    def sub(m):
        w = m.group(0)
        if w[0] not in SURNAMES or re.search(r"(마트|상회|농원|상사|식당|축산|가게|네|집|점|관|원|상|사|장|당)$", w):
            return w
        return w[0] + "O" * (len(w) - 2) + w[-1] if len(w) > 2 else w[0] + "O"
    return re.sub(r"(?<![가-힣])[가-힣]{2,3}(?![가-힣])", sub, name)


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def mfds_category(viol, law):
    if EXCLUDE.search(viol):
        return None
    hyg = HYGIENE_TXT.search(viol) or HYGIENE_LAW.search(law)
    lab = LABEL.search(viol) or LABEL.search(law)
    if hyg and re.search(r"소비기한|유통기한|변조|이물|대장균|부적합|위해", viol):
        return "위생·안전"
    if lab:
        return "원산지·표시"
    return "위생·안전" if hyg else None


def latest(pattern):
    files = sorted(glob.glob(str(RAW / pattern)))
    return files[-1] if files else None


def load_mfds(path):
    raw = open(path, "rb").read()
    if path.endswith(".gz"):
        raw = gzip.decompress(raw)
    for x in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        viol_full = clean(x["VILTCN"])
        disp = clean(x["DSPSCN"])
        if ADMIN.search(viol_full + " " + disp):
            continue
        viol = re.sub(r"^\(\d{8}\)\s*", "", viol_full)
        cat = mfds_category(viol, x["LAWORD_CD_NM"])
        if not cat:
            continue
        m = re.match(r"\((\d{8})\)", viol_full)
        addr = clean(x["ADDR"])
        sido, sgg = region(addr)
        yield {
            "id": "mfds-" + x["DSPSDTLS_SEQ"].strip(),
            "name": clean(x["PRCSCITYPOINT_BSSHNM"]),
            "industry": clean(x["INDUTY_CD_NM"]),
            "address": addr, "sido": sido, "sigungu": sgg,
            "category": cat,
            "item": "",
            "violation": viol,
            "violationDate": d8(m.group(1)) if m else None,
            "disposition": disp or clean(x["DSPS_TYPECD_NM"]),
            "decisionDate": d8(x["DSPS_DCSNDT"]),
            "law": clean(x["LAWORD_CD_NM"]),
            "agency": clean(x["DSPS_INSTTCD_NM"]),
            "publicUntil": (x["PUBLIC_DT"] or "")[:10] or None,
            "correction": "",
            "source": "식품의약품안전처 행정처분 공개 (식품안전나라)",
            "sourceUrl": MFDS_URL,
        }


def load_naqs(path):
    for x in json.load(open(path, encoding="utf-8")):
        addr = clean(re.sub(r"\(통신판매중개업자의 홈페이지 주소[^)]*\)", "", x["address"]))
        online = re.search(r"통신판매중개업자\s*:\s*([^)]+)", x["name"])
        name = clean(re.sub(r"\(통신판매중개업자\s*:[^)]*\)", "", x["name"]))
        if x["industry"] in ("개인", "노점상"):
            name = mask_person(name)
        date = x["date"].replace(".", "-")
        try:
            until = (datetime.date.fromisoformat(date) + datetime.timedelta(days=365)).isoformat()
        except ValueError:
            until = None
        key = "|".join([name, addr, date, x["item"], x["violation"]])
        sido, sgg = region(addr)
        yield {
            "id": "naqs-" + hashlib.sha1(key.encode()).hexdigest()[:12],
            "name": name,
            "industry": x["industry"] + (f" (온라인: {clean(online.group(1))})" if online else ""),
            "address": addr, "sido": sido, "sigungu": sgg,
            "category": "원산지·표시",
            "item": x["item"],
            "violation": x["violation"],
            "violationDate": None,
            "disposition": x["disposition"],
            "decisionDate": date,
            "law": "농수산물의 원산지 표시 등에 관한 법률",
            "agency": x["agency"],
            "publicUntil": until,
            "correction": x["correction"],
            "source": "국립농산물품질관리원 원산지 위반 공표",
            "sourceUrl": NAQS_URL,
        }


def main():
    today = datetime.date.today().isoformat()
    old = {r["id"]: r for r in json.loads(OUT.read_text("utf-8"))} if OUT.exists() else {}
    geo = json.loads(GEO.read_text("utf-8")) if GEO.exists() else {}
    new = []
    p = latest("I0470_*.csv*")
    if p:
        new += load_mfds(p)
    p = latest("naqs_*.json")
    if p:
        new += load_naqs(p)
    for rec in new:
        prev = old.get(rec["id"], {})
        rec["firstSeen"] = prev.get("firstSeen", today)
        rec["lastSeen"] = today
        old[rec["id"]] = rec
    for r in old.values():
        g = geo.get(r["address"])
        r["lat"], r["lng"] = (g["lat"], g["lng"]) if g else (None, None)
        r["expired"] = bool(r["publicUntil"] and r["publicUntil"] < today)
    recs = sorted(old.values(), key=lambda r: r["decisionDate"] or "", reverse=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n]\n", "utf-8")
    (OUT.parent / "meta.json").write_text(json.dumps({"updated": today, "count": len(recs)}, ensure_ascii=False), "utf-8")
    print(f"이번 수집 {len(new)}건, 누적 {len(recs)}건, 좌표 있음 {sum(1 for r in recs if r['lat'])}건")


if __name__ == "__main__":
    main()
