"""A/B 테스트: 광고 소재 A와 B, 차이가 진짜일까

화면 구성 (위에서 아래 순서)
  1. 제목과 핵심 발견
  2. 캠페인별 결과 표 (CTR·CVR의 A → B, 상승률, p값, 판정)
  3. 구매 전환율 차이(B − A)의 95% 신뢰구간 차트
  4. 왼쪽: p값과 신뢰구간 읽는 법 / 오른쪽: A/B 테스트에서 자주 하는 실수

A/B 테스트란?
  같은 캠페인에서 광고 소재(문구·이미지)를 A와 B 두 가지로 만들어
  사람들에게 반반씩 무작위로 보여 주고, 어느 쪽이 더 나은지 비교하는 실험입니다.
  숫자가 조금 다르다고 바로 "B가 낫다"고 하면 안 되고,
  그 차이가 우연으로도 생길 수 있는 크기인지 통계(검정)로 확인합니다.

분석은 app/analysis.py의 abtest() 함수가 합니다. (두 비율의 차이 검정, 95% 신뢰구간)
"""

import pandas as pd                # 표(DataFrame) 다루기
import plotly.graph_objects as go  # 차트 만들기
import streamlit as st             # 화면 만들기

import ui  # 공통 도우미 함수 (ui.py)

# ---------------------------------------------------------------------------
# 1. 데이터 준비
# ---------------------------------------------------------------------------
# d["tests"] : 캠페인마다 검정 결과 하나. 한 항목의 모양:
#   {"campaign": 캠페인, "channel": 채널,
#    "ctr": {"a": A의 CTR, "b": B의 CTR, "lift": 상승률, "p": p값, "significant": 유의한지(True/False)},
#    "cvr": {... 위와 같음 ..., "ci": [신뢰구간 아래 끝, 위 끝]},
#    "level": "win"(B 승리) / "warn"(주의) / "none"(차이 없음), "verdict": 판정 문장}
d = ui.load("abtest")
tests = d["tests"]

ui.header("A/B 테스트", '캠페인마다 소재 A와 B를 반반씩 보여줬습니다. 차이가 "진짜"인지, "우연"인지 통계로 판단합니다.')
ui.insights(d["insights"])

# 판정(level)마다 앞에 붙일 그림 문자
LEVEL_ICON = {"warn": "⚠️", "win": "🏆", "none": "➖"}


def p_text(t: dict) -> str:
    """p값을 표에 넣을 글자로 바꿉니다.

    예) p가 0.0123이고 유의하면 "0.0123 ✔", 유의하지 않으면 "0.3456 "
    :.4f 는 소수점 아래 4자리까지 보여 주라는 뜻입니다.
    """
    return f"{t['p']:.4f} " + ("✔" if t["significant"] else "")


# ---------------------------------------------------------------------------
# 2. 캠페인별 결과 표
# ---------------------------------------------------------------------------
st.subheader("캠페인별 결과")
# 리스트 컴프리헨션 [{...} for t in tests] : 캠페인마다 표의 한 줄(dict)을 만들어 목록으로 모음
# 그 목록을 pd.DataFrame에 넣으면 dict의 키가 열 이름이 됩니다.
show = pd.DataFrame([{
    "캠페인": t["campaign"],
    "채널": t["channel"],
    "CTR A → B": f"{t['ctr']['a']}% → {t['ctr']['b']}%",   # 예) "2.1% → 2.6%"
    "CTR 상승률": t["ctr"]["lift"],
    "CTR p값": p_text(t["ctr"]),
    "CVR A → B": f"{t['cvr']['a']}% → {t['cvr']['b']}%",
    "CVR 상승률": t["cvr"]["lift"],
    "CVR p값": p_text(t["cvr"]),
    "판정": f"{LEVEL_ICON[t['level']]} {t['verdict']}",      # 예) "🏆 B 승리 ..."
} for t in tests])
# 상승률 칸 색칠
#   good(초록) : 유의하면서(significant) 상승(lift > 0)
#   bad(빨강)  : 유의하면서 하락(lift < 0)
#   유의하지 않은 차이는 우연일 수 있으므로 색을 칠하지 않습니다.
#   good/bad에는 줄마다 True/False가 들어 있는 목록을 넘깁니다.
ui.table(
    show,
    fmt={"CTR 상승률": "{:+.1f}%", "CVR 상승률": "{:+.1f}%"},
    good={"CTR 상승률": [t["ctr"]["significant"] and t["ctr"]["lift"] > 0 for t in tests],
          "CVR 상승률": [t["cvr"]["significant"] and t["cvr"]["lift"] > 0 for t in tests]},
    bad={"CTR 상승률": [t["ctr"]["significant"] and t["ctr"]["lift"] < 0 for t in tests],
         "CVR 상승률": [t["cvr"]["significant"] and t["cvr"]["lift"] < 0 for t in tests]},
)

st.caption("✔ = p값이 0.05보다 작음 (차이가 우연이라고 보기 어려움). 상승률은 (B − A) ÷ A, "
           "유의한 상승은 초록, 유의한 하락은 빨강으로 표시합니다.")

# ---------------------------------------------------------------------------
# 3. 신뢰구간 차트
# ---------------------------------------------------------------------------
st.subheader("구매 전환율 차이(B − A)의 95% 신뢰구간")
st.caption("점은 실제로 관찰한 차이, 막대는 진짜 차이가 있을 법한 범위입니다. "
           "막대가 **가운데 0 선**을 걸치면 \"차이가 없을 수도 있다\"는 뜻입니다.")
# 판정마다 점 색: 주의(주황), 승리(초록), 차이 없음(회색)
LEVEL_COLOR = {"warn": ui.ACCENT, "win": ui.GREEN, "none": ui.GRAY}
names = [t["campaign"] for t in tests]                                # y축: 캠페인 이름
diffs = [round(t["cvr"]["b"] - t["cvr"]["a"], 2) for t in tests]     # x축: CVR 차이 B − A (%p)
# 점 + 가로 오차 막대(error_x)로 신뢰구간 그리기
#   %p(퍼센트포인트) : 퍼센트끼리의 '뺄셈' 차이. 2% → 2.5%는 +0.5%p (상승률로는 +25%)
fig = go.Figure(go.Scatter(
    x=diffs, y=names, mode="markers",
    marker=dict(size=10, color=[LEVEL_COLOR[t["level"]] for t in tests]),
    # error_x : 점을 기준으로 좌우로 뻗는 막대
    #   type="data"      : 막대 길이를 직접 숫자로 줌
    #   symmetric=False  : 왼쪽과 오른쪽 길이가 다를 수 있음
    #   array      : 오른쪽 길이 = 신뢰구간 위 끝 − 점 위치
    #   arrayminus : 왼쪽 길이   = 점 위치 − 신뢰구간 아래 끝
    #   zip(tests, diffs) : 검정 결과와 차이를 한 쌍씩 묶어서 꺼냄
    #   thickness=6, width=0 : 굵은 막대로, 양 끝 가로선(캡)은 없이
    #   rgba(37, 99, 235, 0.35) : 반투명 파랑 (마지막 0.35가 투명도)
    error_x=dict(type="data", symmetric=False,
                 array=[t["cvr"]["ci"][1] - x for t, x in zip(tests, diffs)],
                 arrayminus=[x - t["cvr"]["ci"][0] for t, x in zip(tests, diffs)],
                 thickness=6, width=0, color="rgba(37, 99, 235, 0.35)"),
    # customdata : 마우스를 올렸을 때 보여 줄 추가 글자 (hovertemplate에서 %{customdata}로 씀)
    customdata=[f"{t['cvr']['ci'][0]}%p ~ {t['cvr']['ci'][1]}%p · {t['verdict']}" for t in tests],
    hovertemplate="%{y}: 차이 %{x}%p<br>95% 신뢰구간 %{customdata}<extra></extra>",
))
# x=0 위치에 세로 기준선 (막대가 이 선을 걸치면 "차이 없음일 수도")
fig.add_vline(x=0, line_color="#111827", line_width=1.5)
# zeroline=False : Plotly가 자동으로 그리는 0 선은 끔 (위에서 더 진하게 직접 그렸으므로)
fig.update_xaxes(title="구매 전환율 차이 B − A (%p)", ticksuffix="%p", zeroline=False)
fig.update_yaxes(autorange="reversed")  # 첫 캠페인이 맨 위에 오게
# 차트 높이 = 기본 80px + 캠페인 하나당 36px (캠페인 수에 맞춰 늘어남)
ui.chart(fig, height=80 + 36 * len(tests))

# ---------------------------------------------------------------------------
# 4. 설명 표 두 개
# ---------------------------------------------------------------------------
# st.markdown에 마크다운 표 문법을 쓰면 표가 그려집니다.
#   | 머리글 | 머리글 |
#   |---|---|          ← 둘째 줄은 "여기까지가 머리글"이라는 표시
#   | 내용 | 내용 |
# """ ... """ : 여러 줄 글자를 그대로 쓰는 방법
left, right = st.columns(2)
with left:
    st.subheader("p값과 신뢰구간 읽는 법")
    st.markdown("""
| 용어 | 뜻 |
|---|---|
| **p값** | "사실은 두 소재가 똑같은데, 우연히 이만큼 차이가 날 확률". **0.05(5%)보다 작으면** 우연이라고 보기 어려우므로 "차이가 있다(유의하다)"고 판단합니다. |
| **95% 신뢰구간** | 진짜 차이(B−A)가 있을 법한 범위. 막대가 **0 선**을 걸치면 "차이가 없을 수도 있다"는 뜻입니다. |
| **상승률** | (B − A) ÷ A. 예) 2% → 2.5%면 +25%. |
""")
with right:
    st.subheader("A/B 테스트에서 자주 하는 실수")
    st.markdown("""
| 실수 | 왜 문제일까 |
|---|---|
| **클릭률만 보기** | 자극적인 문구는 클릭은 많이 받지만 구매로 이어지지 않을 수 있습니다. 최종 목표(구매) 기준으로 판단하세요. |
| **숫자만 비교하기** | 2.10%와 2.15%는 달라 보여도 통계적으로는 같을 수 있습니다. |
| **너무 일찍 끝내기** | 하루 이틀 결과로 판단하면 우연에 속기 쉽습니다. 기간을 "최근 1개월"로 바꿔 결과가 어떻게 달라지는지 보세요. |
| **검정을 너무 많이 하기** | p값 기준 0.05는 "20번 중 1번은 우연히 유의하게 나올 수 있다"는 뜻입니다. 캠페인 12개를 한꺼번에 검정하면 실제로는 차이가 없는데도 하나쯤 "승리"가 나올 수 있습니다. 유의하다고 나온 결과는 기간을 바꿔 한 번 더 확인하세요. |
| **여러 개를 한꺼번에 바꾸기** | 문구와 이미지와 가격을 동시에 바꾸면 무엇 때문인지 알 수 없습니다. |
""")
