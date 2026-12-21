"""
광고 성과 분석 로직 모음

각 함수는 화면(템플릿)에 바로 넘길 dict를 돌려줍니다.
숫자는 JSON으로 바꿀 수 있도록 파이썬 기본 int/float로 담습니다.

함수 목록 (화면의 페이지 하나 = 함수 하나)
  overview(ds)                    : 개요        - 전체 지표, 주별 추이, 퍼널, 채널별 비중
  channels(ds)                    : 채널        - 채널별 성과, 기기별, 요일별 전환율
  campaigns(ds, 채널, 캠페인)      : 캠페인      - 캠페인별 성과, 최근 8주 변화, 고른 캠페인의 주별 추이
  abtest(ds)                      : A/B 테스트  - 소재 A vs B 비율 차이 검정

모든 함수는 data.py의 Dataset(기간이 적용된 광고 표 ds.ads)을 받습니다.

광고 지표를 계산하는 기본 원칙
  비율(CTR, ROAS 등)은 '줄마다 구한 비율의 평균'이 아니라
  '합계끼리 나눈 값'으로 구해야 정확합니다. (노출이 많은 날과 적은 날을 같은 무게로 섞지 않기 위해)
  그래서 먼저 노출·클릭·비용 ... 을 합친(SUM_COLS) 다음 metrics()로 비율을 계산합니다.
"""

# 함수에 list[dict] 같은 타입 표시를 써도 옛 파이썬에서 오류가 안 나게 해 주는 줄
from __future__ import annotations

import math          # 제곱근(sqrt), 로그(log10), 오차 함수(erf) 등 수학 함수

import pandas as pd  # 표 다루기

from .data import Dataset  # 같은 app 폴더의 data.py (앞의 점 . 은 "같은 폴더")

# 채널을 화면에 보여 줄 순서와 채널별 색
CHANNEL_ORDER = ["검색광고", "SNS광고", "디스플레이광고", "동영상광고", "이메일"]
CHANNEL_COLOR = {"검색광고": "#2563eb", "SNS광고": "#db2777", "디스플레이광고": "#ea580c",
                 "동영상광고": "#7c3aed", "이메일": "#16a34a"}
# 더해서 합계를 낼 열 (노출, 클릭, 광고비, 장바구니, 구매, 매출)
SUM_COLS = ["impressions", "clicks", "cost", "carts", "purchases", "revenue"]
# 요일 이름. pandas의 .dt.weekday는 월요일=0, ..., 일요일=6 이므로 이 순서와 맞음
WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


def div(a: float, b: float) -> float:
    """a ÷ b. b가 0이면 0.0 (0으로 나누기 오류 방지)"""
    return float(a) / float(b) if b else 0.0


def metrics(s: pd.Series | dict) -> dict:
    """노출·클릭·비용·장바구니·구매·매출 합계로 광고 지표를 계산합니다.

    s : 합계 6개가 들어 있는 한 줄 (s["clicks"] 처럼 꺼낼 수 있으면 됨)
    돌려주는 값 : 합계 6개 + 비율 지표 9개가 담긴 dict
    """
    impr, clicks, cost = float(s["impressions"]), float(s["clicks"]), float(s["cost"])
    carts, buys, rev = float(s["carts"]), float(s["purchases"]), float(s["revenue"])
    return {
        "impressions": int(impr),
        "clicks": int(clicks),
        "cost": round(cost, 0),
        "carts": int(carts),
        "purchases": int(buys),
        "revenue": round(rev, 0),
        "ctr": round(div(clicks, impr) * 100, 2),        # 클릭률: 노출 중 클릭 비율
        "cpc": round(div(cost, clicks), 2),              # 클릭당 비용
        "cpm": round(div(cost, impr) * 1000, 2),         # 노출 1,000번당 비용
        "cart_rate": round(div(carts, clicks) * 100, 1), # 클릭 → 장바구니
        "buy_rate": round(div(buys, carts) * 100, 1),    # 장바구니 → 구매
        "cvr": round(div(buys, clicks) * 100, 2),        # 구매 전환율: 클릭 중 구매 비율
        "cpa": round(div(cost, buys), 1),                # 구매 1건당 비용
        "roas": round(div(rev, cost) * 100, 0),          # 광고비 대비 매출 (%)
        "aov": round(div(rev, buys), 1),                 # 객단가
    }


def grouped(df: pd.DataFrame, by: str | list[str], order: list | None = None) -> list[dict]:
    """by(채널, 캠페인, 기기 등)별로 합계를 낸 뒤 지표를 계산해 목록으로 돌려줍니다.

    order : 줄 순서. 주면 그 순서대로(데이터에 있는 것만), 안 주면 가나다순
    돌려주는 값 예) [{"key": "검색광고", "cost": ..., "ctr": ..., "roas": ...}, ...]
    """
    g = df.groupby(by)[SUM_COLS].sum()
    if order:
        # 순서 목록 중 실제로 데이터에 있는 것만 골라서 그 순서로 줄을 맞춤
        g = g.reindex([o for o in order if o in g.index])
    rows = []
    # .iterrows() : 표를 한 줄씩 (줄 이름, 줄 값) 짝으로 꺼냄
    for key, s in g.iterrows():
        m = metrics(s)
        m["key"] = key  # 이름(채널명, 캠페인명 ...)도 함께 담음
        rows.append(m)
    return rows


def add_share(rows: list[dict]) -> None:
    """각 줄에 광고비 비중(cost_share)과 매출 비중(rev_share)을 더합니다. (rows를 직접 고침)

    비중 = 그 줄의 값 ÷ 모든 줄의 합 × 100
    광고비 비중보다 매출 비중이 크면 "돈 값을 하는" 채널(캠페인)입니다.
    """
    tc = sum(r["cost"] for r in rows)       # 광고비 합계
    tr = sum(r["revenue"] for r in rows)    # 매출 합계
    for r in rows:
        r["cost_share"] = round(div(r["cost"], tc) * 100, 1)
        r["rev_share"] = round(div(r["revenue"], tr) * 100, 1)


def weekly(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """월요일부터 일요일까지 주 단위 합계. 기간 앞뒤의 며칠짜리 주는 숫자가 튀므로 뺀다.

    pd.Grouper(key="date", freq="W-MON", label="left", closed="left")
      날짜를 '주' 단위로 묶음. 월요일에 시작하는 주, 이름은 그 주의 월요일 날짜
    w.index + 6일 <= end : 그 주의 일요일까지 데이터가 있는 '꽉 찬 주'만 남김
    """
    w = df.groupby(pd.Grouper(key="date", freq="W-MON", label="left", closed="left"))[SUM_COLS].sum()
    # 세 조건을 모두 만족하는 주만: 노출이 있고, 시작일 이후에 시작하고, 마지막 날 전에 끝남
    w = w[(w["impressions"] > 0) & (w.index >= start) & (w.index + pd.Timedelta(days=6) <= end)]
    # 주마다 비율 계산. zip으로 두 열을 한 쌍씩 꺼내 나눔
    return {
        "labels": [f"{d:%m/%d}" for d in w.index],  # 주 시작일 "09/01"
        "cost": [round(float(v), 0) for v in w["cost"]],
        "revenue": [round(float(v), 0) for v in w["revenue"]],
        "roas": [round(div(r, c) * 100, 0) for r, c in zip(w["revenue"], w["cost"])],
        "ctr": [round(div(c, i) * 100, 2) for c, i in zip(w["clicks"], w["impressions"])],
        "cvr": [round(div(p, c) * 100, 2) for p, c in zip(w["purchases"], w["clicks"])],
    }


# ---------------------------------------------------------------------------
# 1. 개요
# ---------------------------------------------------------------------------

def overview(ds: Dataset) -> dict:
    """개요 페이지: 전체 지표(kpis), 주별 추이, 퍼널, 채널별 비중, 핵심 발견"""
    df = ds.ads
    # 전체 합계 → 지표. df[SUM_COLS].sum() : 열마다 합계 (한 줄짜리 결과)
    total = metrics(df[SUM_COLS].sum())
    channels = grouped(df, "channel", CHANNEL_ORDER)
    add_share(channels)

    # 광고 퍼널: 노출 → 클릭 → 장바구니 → 구매
    funnel = [
        {"label": "노출", "count": total["impressions"]},
        {"label": "클릭", "count": total["clicks"]},
        {"label": "장바구니", "count": total["carts"]},
        {"label": "구매", "count": total["purchases"]},
    ]
    for i, f in enumerate(funnel):
        # 이전 단계 대비 비율 (첫 단계는 100%)
        f["from_prev"] = round(div(f["count"], funnel[i - 1]["count"]) * 100, 2) if i else 100.0
        # 막대 폭(%): 로그 눈금 기준. 노출 대비 구매가 너무 작아서 보통 비율이면 안 보이기 때문
        #   (FastAPI 버전 화면에서 쓰던 값. Streamlit 버전은 Plotly의 로그 축을 써서 이 값을 쓰지 않음)
        f["width"] = max(2.0, 100 * math.log10(max(f["count"], 1)) / math.log10(max(funnel[0]["count"], 10)))

    # ROAS가 가장 높은/낮은 채널
    best = max(channels, key=lambda r: r["roas"]) if channels else None
    worst = min(channels, key=lambda r: r["roas"]) if channels else None
    # 핵심 발견 문장. <b>...</b> 는 굵은 글씨
    insights = [f"광고비 <b>${total['cost']:,.0f}</b>로 매출 <b>${total['revenue']:,.0f}</b>을 만들었습니다 "
                f"(ROAS <b>{total['roas']:.0f}%</b>: 광고비 1달러당 {total['roas'] / 100:.1f}달러)."]
    if best and worst:
        insights.append(f"ROAS가 가장 높은 채널은 <b>{best['key']}</b>({best['roas']:.0f}%), "
                        f"가장 낮은 채널은 <b>{worst['key']}</b>({worst['roas']:.0f}%)입니다.")
    # 광고비 비중이 매출 비중보다 5%p 이상 큰 채널 = 돈을 쓴 만큼 매출을 못 만드는 채널
    over = [r for r in channels if r["cost_share"] - r["rev_share"] >= 5]
    if over:
        r = max(over, key=lambda x: x["cost_share"] - x["rev_share"])
        insights.append(f"<b>{r['key']}</b>는 광고비의 {r['cost_share']}%를 쓰지만 매출은 {r['rev_share']}%만 만듭니다.")

    return {
        "kpis": total,
        "weekly": weekly(df, ds.start, ds.end),
        "funnel": funnel,
        "channels": channels,
        "colors": CHANNEL_COLOR,
        "insights": insights,
    }


# ---------------------------------------------------------------------------
# 2. 채널
# ---------------------------------------------------------------------------

def channels(ds: Dataset) -> dict:
    """채널 페이지: 채널별 성과, 채널 × 기기, 채널별 요일 전환율, 핵심 발견"""
    df = ds.ads
    rows = grouped(df, "channel", CHANNEL_ORDER)
    add_share(rows)

    # 기기별
    #   채널마다 {"channel": 채널, "mobile": 모바일 지표 dict, "pc": PC 지표 dict}
    #   그 기기 데이터가 없으면 .get()이 None을 돌려줌
    devices = []
    for ch in [r["key"] for r in rows]:
        sub = df[df["channel"] == ch]
        # {"모바일": 지표, "PC": 지표} 모양으로 바꿔 두면 이름으로 꺼내기 쉬움
        dv = {r["key"]: r for r in grouped(sub, "device", ["모바일", "PC"])}
        devices.append({"channel": ch, "mobile": dv.get("모바일"), "pc": dv.get("PC")})

    # 요일별 구매 전환율
    # .assign(weekday=...) : 요일 번호 열 추가 (월=0 ... 일=6)
    df = df.assign(weekday=df["date"].dt.weekday)
    week = {}
    for ch in [r["key"] for r in rows]:
        # 요일별 클릭·구매 합계. .reindex(range(7)) : 0~6 모든 요일이 순서대로 있도록 (없으면 0)
        g = df[df["channel"] == ch].groupby("weekday")[["clicks", "purchases"]].sum().reindex(range(7)).fillna(0)
        # 요일마다 CVR = 구매 ÷ 클릭
        week[ch] = [round(div(p, c) * 100, 2) for c, p in zip(g["clicks"], g["purchases"])]

    # 모바일과 PC 데이터가 둘 다 있는 채널만
    mob = [d for d in devices if d["mobile"] and d["pc"]]
    insights = []
    if rows:
        top_ctr = max(rows, key=lambda r: r["ctr"])
        top_cvr = max(rows, key=lambda r: r["cvr"])
        insights.append(f"클릭률은 <b>{top_ctr['key']}</b>({top_ctr['ctr']}%), 구매 전환율은 "
                        f"<b>{top_cvr['key']}</b>({top_cvr['cvr']}%)이 가장 높습니다. "
                        f"클릭을 잘 받는 채널과 구매로 이어지는 채널은 다를 수 있습니다.")
    if mob:
        # 채널마다 (PC CVR ÷ 모바일 CVR)을 구해 평균 → "PC가 모바일보다 몇 배"
        gap = sum(d["pc"]["cvr"] / d["mobile"]["cvr"] for d in mob if d["mobile"]["cvr"]) / len(mob)
        insights.append(f"모든 채널에서 PC의 구매 전환율이 모바일보다 평균 <b>{gap:.1f}배</b> 높습니다. "
                        f"모바일 결제 과정에 개선할 점이 있는지 살펴보세요.")
    # ROAS 100% 미만 = 광고비보다 매출이 적은 채널
    neg = [r for r in rows if r["roas"] < 100]
    for r in neg:
        insights.append(f"<b>{r['key']}</b>의 ROAS는 {r['roas']:.0f}%로 광고비보다 매출이 적습니다. "
                        f"하지만 광고의 목적(브랜드 알리기 등)에 따라 판단은 달라질 수 있습니다.")

    return {
        "rows": rows,
        "devices": devices,
        "weekday": {"labels": WEEKDAYS, "series": week},
        "colors": CHANNEL_COLOR,
        "insights": insights,
    }


# ---------------------------------------------------------------------------
# 3. 캠페인
# ---------------------------------------------------------------------------

def campaigns(ds: Dataset, channel: str, selected: str) -> dict:
    """캠페인 페이지

    channel  : 채널 이름, ""(빈 글자)면 전체 채널
    selected : 주별 추이를 볼 캠페인, ""이거나 목록에 없으면 광고비가 가장 큰 캠페인
    """
    df = ds.ads
    if channel:
        df = df[df["channel"] == channel]
    # {캠페인: 채널} 사전. 캠페인마다 첫 줄만 남겨(drop_duplicates) 채널을 꺼냄
    ch_of = df.drop_duplicates("campaign").set_index("campaign")["channel"].to_dict()
    rows = grouped(df, "campaign")
    add_share(rows)

    # 최근 8주 vs 그 전 8주 ROAS 변화
    #   recent : 마지막 날 기준 최근 8주
    #   before : 그 앞의 8주 (9~16주 전)
    end = ds.end
    recent = df[df["date"] > end - pd.Timedelta(weeks=8)]
    before = df[(df["date"] <= end - pd.Timedelta(weeks=8)) & (df["date"] > end - pd.Timedelta(weeks=16))]
    # {캠페인: ROAS} 사전 두 개
    r_map = {r["key"]: r["roas"] for r in grouped(recent, "campaign")}
    b_map = {r["key"]: r["roas"] for r in grouped(before, "campaign")}
    for r in rows:
        r["channel"] = ch_of.get(r["key"], "")
        r["recent_roas"] = r_map.get(r["key"])  # 해당 기간에 집행 안 했으면 None
        r["before_roas"] = b_map.get(r["key"])
        # ROAS 수준이 캠페인마다 크게 달라서, 차이(%p)가 아니라 변화율(%)로 비교
        #   예) 200% → 150% 면 (150 / 200 - 1) × 100 = -25%
        #   둘 중 하나라도 없거나 0이면 계산할 수 없으므로 None
        r["change"] = (round((r["recent_roas"] / r["before_roas"] - 1) * 100, 1)
                       if r["recent_roas"] and r["before_roas"] else None)
        # 집행 기간 "09/01 ~ 11/30"
        dates = df.loc[df["campaign"] == r["key"], "date"]
        r["period"] = f"{dates.min():%m/%d} ~ {dates.max():%m/%d}"
    rows.sort(key=lambda r: -r["cost"])  # 광고비 큰 순서

    # 주별 추이를 볼 캠페인 정하기
    names = [r["key"] for r in rows]
    if selected not in names:
        selected = names[0] if names else ""  # 없으면 광고비 1위 캠페인
    detail = weekly(df[df["campaign"] == selected], ds.start, ds.end) if selected else None

    insights = []
    losing = [r for r in rows if r["roas"] < 100]
    if losing:
        insights.append("ROAS 100% 미만(광고비 > 매출) 캠페인: "
                        + ", ".join(f"<b>{r['key']}</b>({r['roas']:.0f}%)" for r in losing))
    # 최근 8주 ROAS가 20% 이상 떨어진 캠페인 중 가장 많이 떨어진 2개
    drops = [r for r in rows if r["change"] is not None and r["change"] <= -20]
    for r in sorted(drops, key=lambda x: x["change"])[:2]:
        insights.append(f"<b>{r['key']}</b>의 최근 8주 ROAS({r['recent_roas']:.0f}%)가 그 전 8주({r['before_roas']:.0f}%)보다 "
                        f"<b>{-r['change']:.0f}%</b> 떨어졌습니다. "
                        f"아래 주별 추이에서 언제부터인지 확인해 보세요.")

    return {
        "rows": rows,
        "channel": channel,
        "channels": CHANNEL_ORDER,
        "selected": selected,
        "detail": detail,
        "colors": CHANNEL_COLOR,
        "insights": insights,
        "keep": {"channel": channel, "campaign": selected},
    }


# ---------------------------------------------------------------------------
# 4. A/B 테스트 (광고 소재 비교)
# ---------------------------------------------------------------------------
# 통계 검정의 흐름
#   1) "A와 B는 사실 똑같다"고 가정한다 (귀무가설)
#   2) 그렇다면 지금 본 만큼의 차이가 우연히 나올 확률(p값)을 계산한다
#   3) p값이 0.05보다 작으면 "우연이라고 보기 어렵다 → 차이가 있다(유의하다)"고 판단한다

def _phi(z: float) -> float:
    """표준정규분포 누적확률

    평균 0, 표준편차 1인 종 모양 분포에서 값이 z 이하일 확률.
    예) _phi(0) = 0.5, _phi(1.96) ≈ 0.975
    math.erf(오차 함수)를 이용한 공식으로, scipy 같은 추가 라이브러리 없이 계산합니다.
    """
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def z_test(x1: int, n1: int, x2: int, n2: int) -> dict:
    """
    두 비율 차이 검정 (two-proportion z-test)
    x: 성공 수(예: 구매), n: 시도 수(예: 클릭)

    1이 A, 2가 B입니다.
    돌려주는 값
      a, b        : A, B의 비율(%)
      lift        : 상승률 (B − A) ÷ A (%)
      p           : p값
      ci          : B − A 차이의 95% 신뢰구간 [아래 끝, 위 끝] (%p)
      significant : p값이 0.05보다 작으면 True
    """
    p1, p2 = div(x1, n1), div(x2, n2)  # A, B의 비율
    # 합동 비율: "A와 B가 같다"고 가정할 때의 공통 비율 (둘을 합쳐서 계산)
    pool = div(x1 + x2, n1 + n2)
    # 표준오차(se): 우연만으로 생기는 차이의 크기. 표본(n)이 클수록 작아짐
    se = math.sqrt(pool * (1 - pool) * (div(1, n1) + div(1, n2))) if n1 and n2 else 0
    # z값: 실제 차이가 표준오차의 몇 배인가. 클수록 우연으로 보기 어려움
    z = (p2 - p1) / se if se else 0.0
    # 양쪽 검정 p값: B가 높든 낮든 '이만큼 이상' 차이가 날 확률
    p_value = 2 * (1 - _phi(abs(z)))
    # 차이의 95% 신뢰구간
    #   차이 ± 1.96 × 표준오차. 1.96은 정규분포에서 가운데 95%를 덮는 값
    #   (신뢰구간은 "같다"를 가정하지 않으므로 A, B 각자의 비율로 표준오차를 구함)
    se_diff = math.sqrt(div(p1 * (1 - p1), n1) + div(p2 * (1 - p2), n2)) if n1 and n2 else 0
    lo, hi = (p2 - p1) - 1.96 * se_diff, (p2 - p1) + 1.96 * se_diff
    return {
        "a": round(p1 * 100, 2), "b": round(p2 * 100, 2),
        "lift": round(div(p2 - p1, p1) * 100, 1),
        "p": round(p_value, 4),
        "ci": [round(lo * 100, 2), round(hi * 100, 2)],
        "significant": p_value < 0.05,
    }


def abtest(ds: Dataset) -> dict:
    """A/B 테스트 페이지: 캠페인마다 소재 A와 B의 CTR·CVR을 검정하고 판정합니다."""
    df = ds.ads
    tests = []
    # 캠페인마다 (이름, 그 캠페인의 표)
    for camp, g in df.groupby("campaign"):
        s = g.groupby("creative")[SUM_COLS].sum()  # 소재(A/B)별 합계
        # {"A", "B"} <= 집합 : A와 B가 둘 다 있는지 (부분집합 검사). 하나라도 없으면 건너뜀
        if not {"A", "B"} <= set(s.index):
            continue
        a, b = s.loc["A"], s.loc["B"]
        # CTR 검정: 성공 = 클릭, 시도 = 노출
        ctr = z_test(int(a["clicks"]), int(a["impressions"]), int(b["clicks"]), int(b["impressions"]))
        # CVR 검정: 성공 = 구매, 시도 = 클릭
        cvr = z_test(int(a["purchases"]), int(a["clicks"]), int(b["purchases"]), int(b["clicks"]))
        ma, mb = metrics(a), metrics(b)

        # 판정 (최종 목표인 '구매 전환율'을 기준으로)
        #   warn : CTR과 CVR이 둘 다 유의한데 방향이 반대 (예: B가 클릭은 많이 받는데 구매는 덜 됨)
        #          (cvr lift > 0) != (ctr lift > 0) : 한쪽만 상승이면 True
        #   win  : CVR 차이가 유의함 → 높은 쪽 승리
        #   none : CVR 차이가 유의하지 않음
        if cvr["significant"] and ctr["significant"] and (cvr["lift"] > 0) != (ctr["lift"] > 0):
            verdict, level = "주의: 클릭률과 구매 전환율이 반대로 움직임", "warn"
        elif cvr["significant"]:
            winner = "B" if cvr["lift"] > 0 else "A"
            verdict, level = f"소재 {winner} 승리 (구매 전환율 기준)", "win"
        else:
            verdict, level = "차이 없음: 우연일 수 있음", "none"

        tests.append({
            "campaign": camp,
            "channel": g["channel"].iloc[0],  # 그 캠페인의 채널 (첫 줄 값)
            "a": ma, "b": mb,
            "ctr": ctr, "cvr": cvr,
            "verdict": verdict, "level": level,
        })
    # 정렬: 주의 → 승리 → 차이 없음, 같은 판정 안에서는 p값이 작은 순서
    #   (False가 True보다 앞에 오는 성질을 이용)
    tests.sort(key=lambda t: (t["level"] != "warn", t["level"] != "win", t["cvr"]["p"]))

    insights = []
    warn = [t for t in tests if t["level"] == "warn"]
    for t in warn:
        insights.append(f"<b>{t['campaign']}</b>: 클릭률은 소재 {'B' if t['ctr']['lift'] > 0 else 'A'}가 높지만 "
                        f"구매 전환율은 반대입니다. 클릭만 보고 소재를 고르면 손해일 수 있습니다.")
    wins = [t for t in tests if t["level"] == "win"]
    if wins:
        t = wins[0]  # p값이 가장 작은 승리 캠페인
        better, worse = ("B", "A") if t["cvr"]["lift"] > 0 else ("A", "B")
        # 이긴 쪽 기준 상승률. B가 이겼으면 lift 그대로, A가 이겼으면 (A − B) ÷ B 를 새로 계산
        lift = abs(t["cvr"]["lift"]) if better == "B" else round(abs(div(t["cvr"]["a"] - t["cvr"]["b"], t["cvr"]["b"])) * 100, 1)
        insights.append(f"<b>{t['campaign']}</b>은 소재 {better}의 구매 전환율이 {worse}보다 {lift}% 높고, "
                        f"차이가 우연일 가능성(p값)이 {t['cvr']['p']:.4f}로 매우 낮습니다.")
    none = [t for t in tests if t["level"] == "none"]
    if none:
        insights.append(f"{len(none)}개 캠페인은 두 소재 사이에 의미 있는 차이가 없습니다. "
                        f"숫자가 조금 달라도 '차이 없음'일 수 있다는 것이 A/B 테스트의 핵심입니다.")

    # 신뢰구간 막대를 같은 눈금으로 그리기 위한 최대 폭
    #   (FastAPI 버전 화면에서 HTML 막대 위치(%)를 계산하던 값. Streamlit 버전은 Plotly error_x로 그려서 쓰지 않음)
    #   가운데(50%)가 0, 좌우 45%까지 쓰도록 위치를 계산
    scale = max((abs(v) for t in tests for v in t["cvr"]["ci"]), default=1) or 1
    for t in tests:
        lo, hi = t["cvr"]["ci"]
        diff = t["cvr"]["b"] - t["cvr"]["a"]
        t["bar"] = {"left": 50 + 45 * lo / scale, "width": 45 * (hi - lo) / scale, "point": 50 + 45 * diff / scale}

    return {"tests": tests, "colors": CHANNEL_COLOR, "insights": insights}
