"""캠페인: 갑자기 나빠진 캠페인 찾기

화면 구성 (위에서 아래 순서)
  1. 제목
  2. 채널 고르기 버튼 (전체 채널 / 검색광고 / SNS광고 / ...)
  3. 핵심 발견
  4. 캠페인 표 (행을 클릭해서 캠페인을 고를 수 있음)
  5. 고른 캠페인의 주별 추이
     왼쪽: 광고비·매출(막대) + ROAS(선) / 오른쪽: CTR과 CVR(선 두 개, 축 두 개)

"그 전 8주 대비" 열
  최근 8주 ROAS가 그 앞 8주 ROAS보다 몇 % 변했는지입니다.
  -20% 이하(빨강)는 "갑자기 나빠진" 캠페인, +20% 이상(초록)은 좋아진 캠페인입니다.

분석은 app/analysis.py의 campaigns(데이터, 채널, 캠페인) 함수가 합니다.
"""

import pandas as pd                          # 표(DataFrame) 다루기
import plotly.graph_objects as go            # 차트 만들기
from plotly.subplots import make_subplots    # 왼쪽·오른쪽 축이 두 개인 차트 만들기
import streamlit as st                       # 화면 만들기

import ui                                    # 공통 도우미 함수 (ui.py)
from app.analysis import CHANNEL_ORDER       # 채널 이름 목록 ["검색광고", "SNS광고", ...] (화면에 놓을 순서)

ui.header("캠페인 분석", '표에서 캠페인을 고르면 아래에 주별 추이가 나옵니다. "그 전 8주 대비"로 갑자기 나빠진 캠페인을 찾으세요.')

# ---------------------------------------------------------------------------
# 1. 채널 고르기
# ---------------------------------------------------------------------------
# st.radio : 여러 개 중 하나만 고르는 동그라미 버튼
#   [""] + CHANNEL_ORDER : 맨 앞에 빈 글자("")를 넣어 "전체 채널" 선택지로 씀
#   format_func=lambda c: c or "전체 채널"
#       화면에 보일 글자를 정하는 작은 함수. c가 빈 글자("")면 "전체 채널", 아니면 채널 이름 그대로
#       (c or "전체 채널" : 앞의 값이 비어 있으면 뒤의 값을 쓰라는 파이썬 문법)
#   horizontal=True              : 버튼을 가로로 나란히
#   key="cp_channel"             : 고른 값을 st.session_state에 저장 (페이지를 옮겨도 유지)
#   label_visibility="collapsed" : "채널"이라는 제목 글자는 숨김
channel = st.radio("채널", [""] + CHANNEL_ORDER, format_func=lambda c: c or "전체 채널",
                   horizontal=True, key="cp_channel", label_visibility="collapsed")

# ---------------------------------------------------------------------------
# 2. 캠페인 표
# ---------------------------------------------------------------------------
# 먼저 표를 만들기 위해 캠페인 선택 없이 한 번 계산 (선택 캠페인은 아래에서 다시)
#   ui.load("campaigns", 채널, 캠페인) → analysis.campaigns(데이터, 채널, 캠페인)을 실행
#   캠페인 자리에 ""를 주면 "아직 안 고름"이라는 뜻
#   같은 값으로 다시 부르면 캐시(저장해 둔 결과)를 쓰므로 빠릅니다.
base = ui.load("campaigns", channel, "")
ui.insights(base["insights"])

# base["rows"] : 캠페인마다 한 줄 → 표로 바꾸기
rows = pd.DataFrame(base["rows"])
# 화면에 보여 줄 열만 한글 이름으로 새 표를 만듭니다.
#   pd.DataFrame({"열 이름": 값 목록, ...}) 모양
show = pd.DataFrame({
    "캠페인": rows["key"], "채널": rows["channel"], "집행 기간": rows["period"],
    "광고비": rows["cost"], "매출": rows["revenue"], "ROAS": rows["roas"],
    "CTR": rows["ctr"], "CVR": rows["cvr"], "CPA": rows["cpa"],
    "최근 8주 ROAS": rows["recent_roas"], "그 전 8주 대비": rows["change"],
})
# ui.table : 표를 그리고, 사용자가 클릭한 행 번호를 돌려줌 (안 골랐으면 None)
#   fmt  : 열마다 숫자 모양. "{:+.1f}%"의 + 는 양수에도 + 부호를 붙이라는 뜻 (예: +12.3%)
#   good : 초록 칠할 칸 / bad : 빨강 칠할 칸
#     - ROAS 100% 이상 초록, 미만 빨강
#     - "그 전 8주 대비" +20% 이상 초록, -20% 이하 빨강
#       .fillna(0) : 값이 비어 있는(NaN, 집행 기간이 짧아 비교 불가) 캠페인은 0으로 보고 칠하지 않음
#   select_key : 행 선택 상태를 기억할 이름.
#     채널마다 이름을 다르게(f"cp_table_{channel}") 해서, 채널을 바꾸면 선택이 초기화되게 합니다.
#     (같은 이름을 쓰면 다른 채널 표에서 고른 '행 번호'가 엉뚱한 캠페인을 가리킬 수 있음)
picked = ui.table(
    show,
    fmt={"광고비": "${:,.0f}", "매출": "${:,.0f}", "ROAS": "{:,.0f}%", "CTR": "{:.2f}%", "CVR": "{:.2f}%",
         "CPA": "${:,.1f}", "최근 8주 ROAS": "{:,.0f}%", "그 전 8주 대비": "{:+.1f}%"},
    good={"ROAS": rows["roas"] >= 100, "그 전 8주 대비": rows["change"].fillna(0) >= 20},
    bad={"ROAS": rows["roas"] < 100, "그 전 8주 대비": rows["change"].fillna(0) <= -20},
    select_key=f"cp_table_{channel}",
)
st.caption("행을 고르면 그 캠페인의 주별 추이를 봅니다. (고르지 않으면 광고비가 가장 큰 캠페인)")

# ---------------------------------------------------------------------------
# 3. 고른 캠페인으로 다시 계산
# ---------------------------------------------------------------------------
# 고른 행 번호 → 캠페인 이름. .iloc[번호] : 위에서부터 '번호'째 값 (0부터 셈)
# 안 골랐으면 "" → 분석 함수가 광고비가 가장 큰 캠페인을 대신 골라 줍니다.
selected = rows["key"].iloc[picked] if picked is not None else ""
d = ui.load("campaigns", channel, selected)
# d["detail"] : 고른 캠페인의 주별 값 {"labels": [주 시작일...], "cost": [...], "revenue": [...],
#                                       "roas": [...], "ctr": [...], "cvr": [...]}
# 캠페인이 하나도 없으면(빈 값) 아래 차트는 그리지 않습니다.
w = d["detail"]

# ---------------------------------------------------------------------------
# 4. 고른 캠페인의 주별 추이
# ---------------------------------------------------------------------------
if w:
    left, right = st.columns(2)
    with left:
        # d['selected'] : 실제로 보여 주는 캠페인 이름 (안 골랐을 때 자동으로 고른 것 포함)
        st.subheader(f"{d['selected']} · 주별 광고비 · 매출 · ROAS")
        ui.money_roas(w)  # 광고비·매출 막대 + ROAS 선 (ui.py 참고)
    with right:
        st.subheader(f"{d['selected']} · 주별 클릭률 · 구매 전환율")
        st.caption("ROAS가 떨어졌다면 원인이 클릭률인지, 전환율인지, 클릭 단가인지 나눠 봐야 합니다.")
        # 왼쪽 축(CTR)과 오른쪽 축(CVR)이 따로 있는 차트
        #   CTR은 1~5%, CVR은 0.5~3%처럼 크기가 달라서 축을 나누면 둘 다 변화가 잘 보입니다.
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        # CTR 선 (파랑, 왼쪽 축)
        fig.add_scatter(x=w["labels"], y=w["ctr"], name="CTR(%)", mode="lines+markers",
                        line=dict(color=ui.PRIMARY))
        # CVR 선 (초록, 오른쪽 축: secondary_y=True)
        fig.add_scatter(x=w["labels"], y=w["cvr"], name="CVR(%)", mode="lines+markers",
                        line=dict(color=ui.GREEN), secondary_y=True)
        # type="category" : 날짜 글자를 그대로 한 칸씩 (날짜 사이 간격을 자동으로 계산하지 않음)
        fig.update_xaxes(type="category", title="주 시작일")
        fig.update_yaxes(title="CTR", ticksuffix="%", rangemode="tozero", secondary_y=False)
        # 오른쪽 축은 격자선을 끔 (showgrid=False). 격자선이 두 겹이면 어지러움
        fig.update_yaxes(title="CVR", ticksuffix="%", rangemode="tozero", showgrid=False, secondary_y=True)
        # 마우스를 올리면 같은 주의 CTR과 CVR을 한 상자에 함께 보여 줌
        fig.update_layout(hovermode="x unified")
        ui.chart(fig)
