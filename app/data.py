"""CSV 데이터를 읽고 기간 필터를 적용합니다.

이 파일이 하는 일
  1. data/ad_performance.csv(광고 성과)를 읽어 메모리에 둡니다.
  2. 화면에서 고른 기간("최근 3개월" 등)에 맞춰 데이터를 잘라 줍니다.

ad_performance.csv의 한 줄 = 하루 × 캠페인 × 소재(A/B) × 기기 의 성과
  date(날짜), channel(채널), campaign(캠페인), creative(소재 A/B), device(모바일/PC),
  impressions(노출), clicks(클릭), cost(광고비), carts(장바구니), purchases(구매), revenue(광고 매출)
"""

# 함수에 list[str] 같은 타입 표시를 써도 옛 파이썬에서 오류가 안 나게 해 주는 줄
from __future__ import annotations

from dataclasses import dataclass   # 여러 값을 묶는 '상자(클래스)'를 간단히 만드는 도구
from functools import lru_cache     # 함수 결과를 저장해 두고, 다음에 부르면 다시 계산하지 않는 도구
from pathlib import Path            # 파일·폴더 경로를 다루는 도구

import pandas as pd                 # 표(DataFrame) 다루기

# data 폴더의 위치: 이 파일(app/data.py) → 위로 두 단계(프로젝트 폴더) → data
# 이렇게 하면 어느 폴더에서 실행하든 항상 올바른 data 폴더를 찾습니다.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# 화면의 기간 선택 메뉴: (값, 표시 이름, 개월 수). None은 "자르지 않음(전체)"
PERIODS = [
    ("all", "전체 기간", None),
    ("3m", "최근 3개월", 3),
    ("1m", "최근 1개월", 1),
]


# @dataclass : 아래 클래스를 "값 3개를 담는 상자"로 만들어 줍니다.
#   Dataset(광고 표, 시작일, 마지막일) 처럼 만들고, ds.ads 처럼 꺼내 씁니다.
@dataclass
class Dataset:
    ads: pd.DataFrame        # 광고 성과 표
    start: pd.Timestamp      # 데이터 시작 날짜
    end: pd.Timestamp        # 데이터 마지막 날짜


# @lru_cache(maxsize=1) : 처음 한 번만 CSV를 읽고, 그다음부터는 저장해 둔 결과를 바로 돌려줌
@lru_cache(maxsize=1)
def load_all() -> Dataset:
    """CSV를 읽어 전체 기간 데이터를 돌려줍니다. (프로그램 실행 중 한 번만)"""
    path = DATA_DIR / "ad_performance.csv"
    if not path.exists():
        # 파일이 없으면 무엇을 해야 하는지 알려 주는 오류 (dashboard.py가 화면에 빨간 상자로 보여 줌)
        raise FileNotFoundError(
            "data 폴더에 ad_performance.csv 파일이 없습니다. 먼저 'python scripts/generate_data.py'를 실행하세요."
        )
    # parse_dates=["date"] : 날짜 열을 '날짜' 형식으로 읽음 (그래야 기간·주별 계산 가능)
    # encoding="utf-8-sig" : 엑셀에서 저장한 한글 CSV도 깨지지 않게 읽음
    ads = pd.read_csv(path, parse_dates=["date"], encoding="utf-8-sig")
    return Dataset(ads, ads["date"].min(), ads["date"].max())


def get_dataset(period: str) -> Dataset:
    """선택한 기간에 해당하는 데이터만 남깁니다.

    period : "all", "3m", "1m" 중 하나 (PERIODS의 첫 번째 값)
    """
    full = load_all()
    # {값: 개월 수} 딕셔너리에서 개월 수 찾기. 예) "3m" → 3, "all" → None
    months = dict((p[0], p[2]) for p in PERIODS).get(period)
    if months is None:
        return full  # 전체 기간이면 그대로
    # 꽉 찬 달 단위로 자른다 (예: 마지막 데이터가 11월이고 최근 3개월이면 9월 1일부터)
    #   .to_period("M") : 날짜 → 달, - (months - 1) : 몇 달 전, .to_timestamp() : 그 달 1일
    cutoff = (full.end.to_period("M") - (months - 1)).to_timestamp()
    # 날짜가 기준일 이후인 줄만 남김
    return Dataset(full.ads[full.ads["date"] >= cutoff], cutoff, full.end)
