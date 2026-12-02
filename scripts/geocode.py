"""records.json 의 주소를 카카오 로컬 API로 좌표 변환 -> data/geocode.json (캐시)

사용법: KAKAO_REST_KEY=... python3 geocode.py
이미 변환한 주소는 다시 묻지 않는다. 끝나면 process.py 를 다시 돌려 좌표를 반영한다.
"""
import json, os, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REC = ROOT / "site" / "data" / "records.json"
GEO = ROOT / "data" / "geocode.json"
KEY = os.environ.get("KAKAO_REST_KEY") or sys.exit("KAKAO_REST_KEY 환경변수가 필요합니다")


def call(path, query):
    url = f"https://dapi.kakao.com/v2/local/search/{path}.json?" + urllib.parse.urlencode({"query": query, "size": 1})
    req = urllib.request.Request(url, headers={"Authorization": f"KakaoAK {KEY}"})
    for i in range(3):
        try:
            docs = json.load(urllib.request.urlopen(req, timeout=20))["documents"]
            return docs[0] if docs else None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"카카오 인증 오류 {e.code}: {e.read().decode()[:200]}")
            time.sleep(1 + i)
        except Exception:
            time.sleep(1 + i)
    return None


def candidates(addr):
    a = re.sub(r"\s+", " ", addr)
    yield a
    b = re.sub(r"\([^)]*\)", "", a).strip()          # 괄호 속 동/건물 제거
    yield b
    m = re.match(r"(.+?(?:로|길)\s?\d+(?:-\d+)?(?:번길\s?\d+(?:-\d+)?)?)", b)  # 도로명 + 건물번호까지만
    if m:
        yield m.group(1)
    yield re.sub(r",.*$", "", b)                     # 쉼표 뒤 상세주소 제거


def main():
    recs = json.loads(REC.read_text("utf-8"))
    geo = json.loads(GEO.read_text("utf-8")) if GEO.exists() else {}
    todo = sorted({r["address"] for r in recs if r["address"] and r["address"] not in geo})
    ok = 0
    for i, addr in enumerate(todo, 1):
        hit = None
        for q in dict.fromkeys(candidates(addr)):
            hit = call("address", q) or call("keyword", q)
            if hit:
                break
        geo[addr] = {"lat": round(float(hit["y"]), 6), "lng": round(float(hit["x"]), 6)} if hit else None
        ok += bool(hit)
        if i % 100 == 0:
            GEO.write_text(json.dumps(geo, ensure_ascii=False, indent=0), "utf-8")
            print(f"{i}/{len(todo)}")
        time.sleep(0.05)
    # 실패한 주소(None)는 다음 실행 때 다시 시도하도록 저장하지 않는다
    geo = {k: v for k, v in geo.items() if v}
    GEO.parent.mkdir(parents=True, exist_ok=True)
    GEO.write_text(json.dumps(geo, ensure_ascii=False, indent=0), "utf-8")
    print(f"새 주소 {len(todo)}개 중 {ok}개 변환, 실패 {len(todo) - ok}개")


if __name__ == "__main__":
    main()
