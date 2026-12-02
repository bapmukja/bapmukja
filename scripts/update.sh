#!/usr/bin/env bash
# 매일 업데이트: 농관원 원산지 공표 수집 -> 정리 -> 좌표 변환 -> 정리(좌표 반영)
# 필요: KAKAO_REST_KEY 환경변수.
# 식품안전나라 자료는 해외 접속이 막혀 있어, 식품안전나라에서 I0470 CSV를 내려받아
# raw/I0470_YYYYMMDD.csv.gz 이름으로 올리면 다음 실행 때 반영된다.
set -uo pipefail
cd "$(dirname "$0")"
python3 fetch_naqs.py || echo "::warning::농관원 자료를 받지 못했습니다. 기존 자료로 계속합니다."
python3 process.py
python3 geocode.py || echo "::warning::좌표 변환 일부 실패"
python3 process.py
python3 pages.py || echo "::warning::지역 페이지 생성 실패"
