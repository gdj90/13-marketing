"""
채널: 어느 채널이 클릭을 받고, 어느 채널이 구매로 이어지나

화면 구성 (위에서 아래 순서)
  1. 제목과 핵심 발견
  2. 채널 성과표 (광고비, 노출, 클릭, CTR, CPC, 구매, CVR, CPA, 매출, ROAS)
  3. 왼쪽: 광고비 비중 vs 매출 비중(막대) / 오른쪽: CTR vs CVR(점 그래프, 원 크기 = 광고비)
  4. 왼쪽: 기기별 성과 표(모바일 vs PC) / 오른쪽: 요일별 구매 전환율(선)

채널: 검색광고, SNS광고, 디스플레이광고, 동영상광고, 이메일
분석은 app/analysis.py의 channels() 함수가 합니다.
"""

import pandas as pd                # 표(DataFrame) 다루기
import plotly.graph_objects as go  # 차트 만들기
import streamlit as st             # 화면 만들기

import ui  # 공통 도우미 함수 (ui.py)

# ---------------------------------------------------------------------------
# 1. 데이터 준비
# ---------------------------------------------------------------------------
# d 안에 들어 있는 것: rows(채널별 지표), devices(채널 × 기기), weekday(요일별 CVR),
#                      colors(채널별 색), insights
d = ui.load("channels")
rows = pd.DataFrame(d["rows"])
colors = d["colors"]  # {"검색광고": "#2563eb", "SNS광고": "#db2777", ...}

ui.header("채널 분석", "어느 채널이 클릭을 잘 받고, 어느 채널이 구매로 잘 이어지는지 비교합니다.")
ui.insights(d["insights"])

# ---------------------------------------------------------------------------
# 2. 채널 성과표
# ---------------------------------------------------------------------------
st.subheader("채널 성과표")
# 필요한 열만 골라 순서를 정하고, 한글 이름으로 바꿉니다.
# 줄 끝의 \ (역슬래시) : "다음 줄에 이어집니다"라는 뜻. 긴 코드를 두 줄로 나눌 때 씀
show = rows[["key", "cost", "impressions", "clicks", "ctr", "cpc", "purchases", "cvr", "cpa", "revenue", "roas"]] \
    .rename(columns={"key": "채널", "cost": "광고비", "impressions": "노출", "clicks": "클릭", "ctr": "CTR",
                     "cpc": "CPC", "purchases": "구매", "cvr": "CVR", "cpa": "CPA", "revenue": "매출",
                     "roas": "ROAS"})
# ROAS 100% 이상은 초록, 미만은 빨강
ui.table(show, fmt={"광고비": "${:,.0f}", "노출": "{:,}", "클릭": "{:,}", "CTR": "{:.2f}%", "CPC": "${:.2f}",
                    "구매": "{:,}", "CVR": "{:.2f}%", "CPA": "${:,.1f}", "매출": "${:,.0f}", "ROAS": "{:,.0f}%"},
         good={"ROAS": rows["roas"] >= 100}, bad={"ROAS": rows["roas"] < 100})

# ---------------------------------------------------------------------------
# 3. 비중 비교와 CTR vs CVR
# ---------------------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("광고비 비중 vs 매출 비중")
    st.caption('광고비 비중보다 매출 비중이 크면 "돈 값을 하는" 채널입니다.')
    # 채널마다 막대 두 개(광고비 비중 회색, 매출 비중 파랑)를 나란히
    fig = go.Figure([
        go.Bar(x=rows["key"], y=rows["cost_share"], name="광고비 비중(%)", marker_color=ui.GRAY),
        go.Bar(x=rows["key"], y=rows["rev_share"], name="매출 비중(%)", marker_color=ui.PRIMARY),
    ])
    fig.update_yaxes(ticksuffix="%")
    ui.chart(fig)

with right:
    st.subheader("클릭률(CTR) vs 구매 전환율(CVR)")
    st.caption("원 크기 = 광고비. 오른쪽 위로 갈수록 클릭도 잘 받고 구매로도 잘 이어집니다.")
    # 채널마다 점(원) 하나씩. 채널마다 따로 만들어야 범례에 채널 이름이 하나씩 생깁니다.
    #   x=[값], y=[값] : 점이 하나뿐이라도 목록으로 넘겨야 함
    #   size : 광고비가 가장 큰 채널을 기준(1)으로 비율을 구해 12~52px 크기로
    #   hovertemplate의 %{{x}} : f-string 안에서 중괄호를 글자로 쓰려고 두 번 씀 → Plotly의 %{x}
    fig = go.Figure([
        go.Scatter(x=[r["ctr"]], y=[r["cvr"]], name=r["key"], mode="markers",
                   marker=dict(size=12 + (r["cost"] / rows["cost"].max()) * 40, color=colors[r["key"]],
                               opacity=0.75),
                   hovertemplate=f"{r['key']}: CTR %{{x}}%, CVR %{{y}}%<extra></extra>")
        for r in d["rows"]
    ])
    # x축은 로그 눈금: 채널별 CTR이 0.5%~7%로 차이가 커서, 보통 눈금이면 작은 값들이 왼쪽에 몰림
    #   tickvals : 눈금을 표시할 위치를 직접 정함 (로그 눈금의 기본 눈금 글자가 복잡하게 나와서)
    fig.update_xaxes(type="log", title="CTR (클릭률, 로그 눈금)", ticksuffix="%",
                     tickvals=[0.2, 0.5, 1, 2, 5, 10, 20])
    fig.update_yaxes(title="CVR (구매 전환율)", ticksuffix="%", rangemode="tozero")
    ui.chart(fig)

# ---------------------------------------------------------------------------
# 4. 기기별, 요일별
# ---------------------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("기기별 성과")
    # d["devices"] = [{"channel": "검색광고", "mobile": {모바일 지표...}, "pc": {PC 지표...}}, ...]
    # 표 한 줄에 '채널 하나'가 오도록 dict를 새로 만들어 dev 목록에 모읍니다.
    dev = []
    for x in d["devices"]:
        # 혹시 그 기기의 데이터가 없으면(None) 빈 dict {}로 바꿔서, 아래 .get()이 오류 없이 None을 돌려주게
        m, p = x["mobile"] or {}, x["pc"] or {}
        dev.append({"채널": x["channel"],
                    "CTR 모바일": m.get("ctr"), "CTR PC": p.get("ctr"),
                    "CVR 모바일": m.get("cvr"), "CVR PC": p.get("cvr"),
                    "ROAS 모바일": m.get("roas"), "ROAS PC": p.get("roas")})
    ui.table(pd.DataFrame(dev), fmt={"CTR 모바일": "{:.2f}%", "CTR PC": "{:.2f}%", "CVR 모바일": "{:.2f}%",
                                     "CVR PC": "{:.2f}%", "ROAS 모바일": "{:,.0f}%", "ROAS PC": "{:,.0f}%"})

with right:
    st.subheader("요일별 구매 전환율(CVR)")
    # 마크다운에서 줄 끝에 빈칸 두 개 + \n 을 넣으면 같은 문단 안에서 줄바꿈이 됩니다.
    st.caption('요일에 따라 예산을 다르게 쓰는 "요일 입찰 조정"의 근거가 됩니다. '
               "범례에서 이메일을 눌러 끄면 다른 채널의 차이가 잘 보입니다.  \n"
               "이메일의 화요일 값이 낮은 이유: 화요일에만 보내는 뉴스레터(전환율 낮음)가 섞이기 때문입니다. "
               "무엇이 섞였는지에 따라 평균이 달라집니다.")
    # wk = {"labels": ["월", "화", ..., "일"], "series": {"검색광고": [요일별 CVR 7개], ...}}
    wk = d["weekday"]
    # 채널마다 선 하나씩. .items() : 딕셔너리에서 (키, 값) 짝을 하나씩 꺼냄
    fig = go.Figure([
        go.Scatter(x=wk["labels"], y=vals, name=ch, mode="lines+markers",
                   line_color=colors[ch])
        for ch, vals in wk["series"].items()
    ])
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    ui.chart(fig)
