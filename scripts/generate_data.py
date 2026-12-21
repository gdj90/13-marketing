"""
실습용 가상 광고 성과 데이터 생성기

광고 채널 5개, 캠페인 12개의 6개월치 일별 성과(노출 → 클릭 → 장바구니 → 구매)를 만들어
data/ad_performance.csv 로 저장합니다.

    python scripts/generate_data.py

한 줄 = 하루 × 캠페인 × 광고 소재(A/B) × 기기(모바일/PC)
데이터 안에는 분석으로 찾아낼 "숨은 이야기"가 들어 있습니다. (README의 '강사용 정답' 참고)

데이터를 만드는 방식
  날짜를 하루씩 넘기면서, 그날 집행 중인 캠페인마다
    1) 그날의 노출 수를 정하고 (캠페인 기본값 × 요일·시즌·이벤트 배수 × 약간의 무작위 흔들림)
    2) 소재(A/B)와 기기(모바일/PC)로 나눈 뒤
    3) 노출 → 클릭 → 장바구니 → 구매를 확률(주사위)로 차례로 걸러 내고
    4) 클릭 수로 광고비, 구매 수로 매출을 계산합니다.
  캠페인 설정과 배수 안에 '숨은 이야기'를 심어 두어, 분석하면 그 패턴이 드러납니다.

※ 학생들에게 배포할 때는 이 파일의 '숨은 이야기' 주석이 정답이 된다는 점에 주의하세요.
"""

# 함수에 list[dict] 같은 타입 표시를 써도 옛 파이썬에서 오류가 안 나게 해 주는 줄
from __future__ import annotations

import csv                            # CSV 파일 쓰기
from datetime import date, timedelta  # 날짜(시각 없이)와 날짜 간격
from pathlib import Path              # 파일·폴더 경로 다루기

import numpy as np                    # 난수(무작위 수) 만들기, 숫자 계산

# ---------------------------------------------------------------------------
# 기본 설정
# ---------------------------------------------------------------------------
SEED = 2026                 # 난수 시드: 같은 값이면 매번 똑같은 데이터가 나옴
START = date(2026, 6, 1)    # 데이터 시작일
END = date(2026, 11, 30)    # 데이터 마지막 날
# 저장할 폴더: 이 파일(scripts/generate_data.py) → 위로 두 단계(프로젝트 폴더) → data
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
# 난수 생성기. 이 파일의 모든 '무작위'는 이 rng 하나에서 나옵니다.
#   (lognormal, poisson, binomial, gamma는 main()에서 설명)
# ※ 난수를 뽑는 순서가 바뀌면 같은 시드라도 다른 데이터가 나옵니다.
rng = np.random.default_rng(SEED)

# 블랙프라이데이 기간 (시작일, 마지막 날)
BLACK_FRIDAY = (date(2026, 11, 20), date(2026, 11, 30))

# 채널별 모바일 비중 (나머지는 PC). 예) SNS광고 노출의 85%는 모바일
MOBILE_SHARE = {"검색광고": 0.60, "SNS광고": 0.85, "디스플레이광고": 0.70, "동영상광고": 0.80, "이메일": 0.55}

# 캠페인 설정
#  impr: 하루 노출 수 / ctr: 클릭률 / cpc: 클릭당 비용($) / cart: 클릭→장바구니 / buy: 장바구니→구매 / aov: 객단가($)
#  ab: 소재별 (클릭률 배수, 구매 전환 배수)
#  이메일의 cpc는 발송 도구 비용과 콘텐츠 제작비를 클릭 수로 나눈 값
#  start / end : 집행 기간 (없으면 전체 기간 내내 집행)
#  weekly      : 그 요일에만 집행 (월=0, 화=1, ... 일=6)
#  dict(이름=값, ...) 는 {"이름": 값, ...} 과 같은 dict를 만드는 다른 쓰는 법
CAMPAIGNS = [
    dict(channel="검색광고", name="브랜드 키워드", impr=3000, ctr=0.090, cpc=0.80, cart=0.25, buy=0.45, aov=95,
         ab={"A": (1.00, 1.00), "B": (1.05, 1.00)}),
    dict(channel="검색광고", name="일반 키워드 - 아우터", impr=20000, ctr=0.035, cpc=1.20, cart=0.12, buy=0.30, aov=140,
         # 숨은 이야기: B 소재는 클릭은 많이 받지만(자극적 문구) 구매는 덜 함
         ab={"A": (1.00, 1.00), "B": (1.35, 0.70)}),
    dict(channel="검색광고", name="일반 키워드 - 신발", impr=15000, ctr=0.030, cpc=1.00, cart=0.11, buy=0.28, aov=110,
         ab={"A": (1.00, 1.00), "B": (0.95, 1.05)}),
    dict(channel="SNS광고", name="신규 고객 - 관심사 타겟", impr=120000, ctr=0.011, cpc=0.55, cart=0.06, buy=0.22, aov=85,
         ab={"A": (1.00, 1.00), "B": (1.10, 1.00)}),
    dict(channel="SNS광고", name="리타겟팅 - 장바구니 이탈", impr=25000, ctr=0.022, cpc=0.70, cart=0.20, buy=0.40, aov=100,
         # 숨은 이야기: B 소재(할인 쿠폰 문구)가 구매 전환이 확실히 높음
         ab={"A": (1.00, 1.00), "B": (1.05, 1.35)}),
    dict(channel="SNS광고", name="인플루언서 협업", impr=60000, ctr=0.016, cpc=0.90, cart=0.07, buy=0.20, aov=90,
         start=date(2026, 8, 1), end=date(2026, 9, 30),
         ab={"A": (1.00, 1.00), "B": (0.90, 1.05)}),
    dict(channel="SNS광고", name="겨울 신상 런칭", impr=80000, ctr=0.014, cpc=0.60, cart=0.08, buy=0.25, aov=130,
         start=date(2026, 10, 15),
         ab={"A": (1.00, 1.00), "B": (1.08, 1.02)}),
    dict(channel="디스플레이광고", name="배너 - 시즌오프", impr=200000, ctr=0.0035, cpc=0.45, cart=0.04, buy=0.18, aov=80,
         end=date(2026, 8, 31),
         # 숨은 이야기: 두 소재가 사실상 같음 → A/B 테스트에서 "차이 없음"이 나와야 함
         ab={"A": (1.00, 1.00), "B": (1.00, 1.00)}),
    dict(channel="디스플레이광고", name="리타겟팅 배너", impr=50000, ctr=0.008, cpc=0.50, cart=0.12, buy=0.35, aov=95,
         ab={"A": (1.00, 1.00), "B": (0.92, 1.00)}),
    dict(channel="동영상광고", name="브랜드 필름", impr=150000, ctr=0.005, cpc=1.10, cart=0.03, buy=0.18, aov=90,
         # 숨은 이야기: 직접 매출은 적자(ROAS < 100%)지만, 브랜드를 알리는 목적의 광고
         ab={"A": (1.00, 1.00), "B": (1.15, 0.95)}),
    dict(channel="이메일", name="주간 뉴스레터", impr=9000, ctr=0.040, cpc=0.50, cart=0.15, buy=0.35, aov=90,
         weekly=1,  # 화요일에만 발송
         ab={"A": (1.00, 1.00), "B": (1.20, 1.00)}),
    dict(channel="이메일", name="장바구니 리마인드", impr=600, ctr=0.12, cpc=0.40, cart=0.40, buy=0.45, aov=100,
         ab={"A": (1.00, 1.00), "B": (1.00, 1.10)}),
]


def day_factors(c: dict, d: date) -> tuple[float, float, float, float]:
    """그날의 (노출, 클릭률, 구매전환, 클릭단가) 배수

    c : 캠페인 설정, d : 날짜
    네 값 모두 1.0(보통)에서 시작해, 요일·이벤트·시즌에 따라 곱해 나갑니다.
    *= 는 "곱해서 다시 담기" (impr *= 1.15 → impr = impr × 1.15)
    """
    impr = ctr = cvr = cpc = 1.0
    weekend = d.weekday() >= 5  # 토(5)·일(6)이면 True
    # 주말에는 SNS·동영상 노출과 구매가 늘고, 검색은 조금 줄어든다
    #   A if 조건 else B : 조건이 맞으면 A, 아니면 B
    if c["channel"] in ("SNS광고", "동영상광고"):
        impr *= 1.15 if weekend else 0.95
        cvr *= 1.12 if weekend else 0.97
    elif c["channel"] == "검색광고":
        impr *= 0.85 if weekend else 1.05
    # 숨은 이야기: 10월부터 '신규 고객 - 관심사 타겟' 예산을 2배로 늘림
    #   → 같은 사람에게 반복 노출되며 클릭률·전환율이 떨어짐 (수확 체감)
    if c["name"] == "신규 고객 - 관심사 타겟" and d >= date(2026, 10, 1):
        impr *= 2.0
        ctr *= 0.82
        cvr *= 0.68
    # 블랙프라이데이: 노출·전환 증가, 경쟁으로 클릭 단가 상승
    if BLACK_FRIDAY[0] <= d <= BLACK_FRIDAY[1]:
        impr *= 1.5
        cvr *= 1.35
        cpc *= 1.25
    # 가을·겨울 성수기 (달별 노출 배수. 여름은 낮고 11월이 가장 높음)
    impr *= {6: 0.9, 7: 0.85, 8: 0.9, 9: 1.0, 10: 1.05, 11: 1.15}[d.month]
    return impr, ctr, cvr, cpc


def main() -> None:
    """날짜를 하루씩 넘기며 캠페인 × 소재 × 기기별 성과를 만들고 CSV로 저장합니다."""
    # data 폴더가 없으면 만들기
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    d = START
    while d <= END:  # 시작일부터 마지막 날까지 하루씩
        for c in CAMPAIGNS:
            # 집행 기간이 아니면 건너뜀. c.get("start", START) : start가 없으면 START
            if d < c.get("start", START) or d > c.get("end", END):
                continue
            # 특정 요일에만 집행하는 캠페인이면, 그 요일이 아닌 날은 건너뜀
            if c.get("weekly") is not None and d.weekday() != c["weekly"]:
                continue
            f_impr, f_ctr, f_cvr, f_cpc = day_factors(c, d)
            # 그날 캠페인 전체 노출 수(기대값)
            #   rng.lognormal(0, 0.12) : 1 근처에서 ±12% 정도 흔들리는 무작위 배수 (매일 조금씩 다르게)
            day_impr = c["impr"] * f_impr * rng.lognormal(0, 0.12)
            # 소재 A/B마다. .items() : (소재 이름, (클릭률 배수, 전환 배수))를 하나씩 꺼냄
            for creative, (ab_ctr, ab_cvr) in c["ab"].items():
                for device in ("모바일", "PC"):
                    # 이 기기의 노출 비중 (모바일 비중 또는 1 - 모바일 비중)
                    share = MOBILE_SHARE[c["channel"]] if device == "모바일" else 1 - MOBILE_SHARE[c["channel"]]
                    # 모바일은 클릭은 잘 하지만 구매는 덜 하고, PC는 그 반대
                    d_ctr, d_cvr = (1.10, 0.75) if device == "모바일" else (0.85, 1.45)

                    # 노출 수: 기대값 = 그날 노출 × 기기 비중 ÷ 2(소재 A/B 반반)
                    #   rng.poisson(기대값) : 기대값 근처의 무작위 정수 (개수를 셀 때 쓰는 분포)
                    impressions = int(rng.poisson(day_impr * share / 2))
                    # 이 조합의 클릭률 = 기본 클릭률 × 그날 배수 × 소재 배수 × 기기 배수 (최대 90%)
                    ctr = min(0.9, c["ctr"] * f_ctr * ab_ctr * d_ctr)
                    # rng.binomial(n, p) : n번 시도해서 확률 p로 성공한 횟수
                    #   → 노출 impressions번 중 클릭한 횟수
                    clicks = int(rng.binomial(impressions, ctr))
                    # 장바구니·구매도 같은 방식. 구매 전환 배수(f_cvr × ab_cvr × d_cvr)를
                    # 두 단계(클릭→장바구니, 장바구니→구매)에 나눠 주려고 각각 제곱근(np.sqrt)을 곱함
                    #   → 두 단계를 곱하면 원래 배수가 됨 (√x × √x = x)
                    carts = int(rng.binomial(clicks, min(0.95, c["cart"] * np.sqrt(f_cvr * ab_cvr * d_cvr))))
                    purchases = int(rng.binomial(carts, min(0.95, c["buy"] * np.sqrt(f_cvr * ab_cvr * d_cvr))))
                    # 광고비 = 클릭 수 × 클릭당 비용 × 그날 단가 배수 × ±8% 흔들림
                    cost = clicks * c["cpc"] * f_cpc * float(rng.lognormal(0, 0.08))
                    # 매출 = 구매 수 × 객단가 근처의 무작위 합계
                    #   rng.gamma(구매 수 × 4, 객단가 ÷ 4) : 평균이 '구매 수 × 객단가'인 양수 무작위 값
                    #   구매가 0건이면 매출 0
                    revenue = float(rng.gamma(purchases * 4, c["aov"] / 4)) if purchases else 0.0

                    rows.append({
                        "date": d.isoformat(),  # "2026-06-01" 모양 글자
                        "channel": c["channel"],
                        "campaign": c["name"],
                        "creative": creative,
                        "device": device,
                        "impressions": impressions,
                        "clicks": clicks,
                        "cost": round(cost, 2),
                        "carts": carts,
                        "purchases": purchases,
                        "revenue": round(revenue, 2),
                    })
        d += timedelta(days=1)  # 다음 날로

    # CSV로 저장
    #   newline=""          : 윈도우에서 줄 사이에 빈 줄이 생기지 않게
    #   encoding="utf-8-sig": 엑셀에서 열어도 한글이 깨지지 않게
    #   DictWriter          : dict의 키를 열 이름(머리글)으로 씀
    with (DATA_DIR / "ad_performance.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"ad_performance {len(rows):,}줄 ({START} ~ {END})")
    print(f"저장 위치: {DATA_DIR}")


# 이 파일을 직접 실행했을 때만 main()을 실행 (다른 파일에서 import할 때는 실행 안 됨)
if __name__ == "__main__":
    main()
