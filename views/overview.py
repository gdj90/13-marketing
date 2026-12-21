"""
개요: 광고비와 성과 한눈에 보기

화면 구성 (위에서 아래 순서)
  1. 제목과 핵심 발견
  2. 숫자 카드 8개 (두 줄): 광고비, 광고 매출, ROAS, 구매 수 / CTR, CPC, CVR, CPA
  3. 주별 광고비·매출(막대) + ROAS(선)
  4. 왼쪽: 광고 퍼널(노출 → 클릭 → 장바구니 → 구매) + 지표 설명 / 오른쪽: 채널별 광고비 비중(도넛) + 표

주요 광고 지표
  CTR(클릭률) = 클릭 ÷ 노출      CPC(클릭당 비용) = 광고비 ÷ 클릭
  CVR(전환율) = 구매 ÷ 클릭      CPA(구매당 비용) = 광고비 ÷ 구매
  ROAS(광고비 대비 매출) = 광고 매출 ÷ 광고비 × 100

분석은 app/analysis.py의 overview() 함수가 합니다.
"""

import pandas as pd                # 표(DataFrame) 다루기
import plotly.graph_objects as go  # 차트 만들기
import streamlit as st             # 화면 만들기

import ui  # 공통 도우미 함수 (ui.py)

# ---------------------------------------------------------------------------
# 1. 데이터 준비
# ---------------------------------------------------------------------------
# d 안에 들어 있는 것: kpis(전체 지표), weekly(주별 추이), funnel(퍼널 4단계),
#                      channels(채널별 지표), colors(채널별 색), insights
d = ui.load("overview")
k = d["kpis"]

# ---------------------------------------------------------------------------
# 2. 제목, 핵심 발견, 숫자 카드 8개
# ---------------------------------------------------------------------------
ui.header("개요", "광고비를 얼마나 쓰고, 노출 → 클릭 → 장바구니 → 구매로 얼마나 이어졌는지 봅니다.")
ui.insights(d["insights"])

# 첫째 줄: 돈과 결과
ui.kpis([
    ("광고비", f"${k['cost']:,.0f}", "Cost"),
    ("광고 매출", f"${k['revenue']:,.0f}", "광고를 클릭하고 구매한 금액"),
    ("ROAS", f"{k['roas']:,.0f}%", "광고 매출 ÷ 광고비"),
    ("구매 수", f"{k['purchases']:,}건", f"객단가 ${k['aov']}"),
])
# 둘째 줄: 효율 지표 (ui.kpis를 한 번 더 부르면 한 줄이 더 생김)
ui.kpis([
    ("CTR (클릭률)", f"{k['ctr']}%", "노출 중 클릭한 비율"),
    ("CPC (클릭당 비용)", f"${k['cpc']}", "클릭 1번에 쓴 돈"),
    ("CVR (구매 전환율)", f"{k['cvr']}%", "클릭 중 구매한 비율"),
    ("CPA (구매당 비용)", f"${k['cpa']}", "구매 1건을 만드는 데 쓴 돈"),
])

# ---------------------------------------------------------------------------
# 3. 주별 추이
# ---------------------------------------------------------------------------
st.subheader("주별 광고비 · 매출 · ROAS")
# 광고비·매출 막대 + ROAS 선. 자세한 내용은 ui.py의 money_roas() 참고
ui.money_roas(d["weekly"], height=380)

# ---------------------------------------------------------------------------
# 4. 광고 퍼널과 채널별 비중
# ---------------------------------------------------------------------------
left, right = st.columns([3, 2])
with left:
    st.subheader("광고 퍼널: 노출에서 구매까지")
    st.caption("막대 길이는 로그 눈금입니다 (노출이 구매보다 수천 배 많기 때문).")
    # d["funnel"] = [{"label": "노출", "count": 1억, "from_prev": 100.0}, {"label": "클릭", ...}, ...]
    f = pd.DataFrame(d["funnel"])
    # 막대 옆에 쓸 글자 만들기
    #   첫 단계(노출) : "105,365,907"
    #   나머지        : "1,192,144  (이전 단계의 1.13%)"
    # enumerate : (번호, 값) 짝으로 꺼냄 → i == 0 이면 첫 단계
    # zip(f["count"], f["from_prev"]) : 수와 비율을 한 쌍씩 묶어서 꺼냄
    text = [f"{c:,}" if i == 0 else f"{c:,}  (이전 단계의 {p}%)"
            for i, (c, p) in enumerate(zip(f["count"], f["from_prev"]))]
    # 가로 막대로 퍼널 그리기
    #   textposition="outside" : 막대 바깥(오른쪽)에 글자
    #   marker_color : 앞 3단계는 파랑, 구매만 초록
    fig = go.Figure(go.Bar(x=f["count"], y=f["label"], orientation="h", text=text,
                           textposition="outside", marker_color=[ui.PRIMARY] * 3 + [ui.GREEN],
                           hovertemplate="%{y}: %{x:,}<extra></extra>"))
    # 로그 눈금(type="log"): 1억과 3만처럼 크기 차이가 아주 큰 값을 한 차트에 보이게 하는 방법
    #   보통 눈금은 0, 1억, 2억 ... (같은 간격 = 같은 차이)
    #   로그 눈금은 1, 10, 100, 1000 ... (같은 간격 = 같은 '배수')
    #   보통 눈금이면 구매(3만) 막대는 노출(1억)의 0.03%라 거의 안 보입니다.
    # showticklabels=False : 눈금 숫자는 숨김 (막대 옆 글자로 충분)
    # range=[0, 10.5]      : 로그 눈금에서 10^0=1 ~ 10^10.5 범위. 오른쪽에 글자가 들어갈 여유를 둠
    fig.update_xaxes(type="log", showticklabels=False, range=[0, 10.5])
    fig.update_yaxes(autorange="reversed")  # 노출이 맨 위에 오게
    ui.chart(fig, height=300)
    ui.note(
        "**CTR** = 클릭 ÷ 노출 · **CVR** = 구매 ÷ 클릭 · **CPC** = 광고비 ÷ 클릭 · **CPA** = 광고비 ÷ 구매 · "
        "**ROAS** = 광고 매출 ÷ 광고비 × 100 (100%보다 낮으면 광고비보다 매출이 적음)"
    )

with right:
    st.subheader("채널별 광고비 비중")
    ch = pd.DataFrame(d["channels"])  # 채널마다 key(이름), cost, revenue, roas ...
    # 도넛 차트. 채널마다 정해 둔 색(d["colors"])을 채널 순서대로 꺼내서 씀
    #   [d["colors"][c] for c in ch["key"]] : 채널 이름 → 색 목록
    fig = go.Figure(go.Pie(labels=ch["key"], values=ch["cost"], hole=0.55, sort=False,
                           marker_colors=[d["colors"][c] for c in ch["key"]], textinfo="percent"))
    ui.chart(fig, height=280)
    show = ch[["key", "cost", "revenue", "roas"]].rename(
        columns={"key": "채널", "cost": "광고비", "revenue": "매출", "roas": "ROAS"})
    # ROAS 100% 이상(광고비보다 매출이 많음)은 초록, 미만은 빨강
    ui.table(show, fmt={"광고비": "${:,.0f}", "매출": "${:,.0f}", "ROAS": "{:,.0f}%"},
             good={"ROAS": ch["roas"] >= 100}, bad={"ROAS": ch["roas"] < 100})
