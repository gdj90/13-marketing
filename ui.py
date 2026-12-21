"""
화면 공통 도우미 (ui.py)

여러 페이지(views/*.py)가 똑같이 쓰는 코드를 한곳에 모아 둔 파일입니다.
같은 코드를 페이지마다 복사해 두면, 고칠 때 모든 페이지를 다 고쳐야 하니까요.
페이지 파일에서는 `import ui` 한 줄로 불러와 `ui.kpis(...)`처럼 씁니다.

이 파일에 있는 함수
- period()    : 사이드바에서 고른 기간 알아내기
- load()      : 분석 결과를 계산하고 캐시(기억)해 두기
- md()        : 분석 결과 문장을 화면용 글자로 바꾸기
- header()    : 페이지 제목
- insights()  : 핵심 발견 상자
- kpis()      : 숫자 카드 한 줄
- note()      : 용어 설명 상자
- chart()     : Plotly 차트 공통 모양
- combo()     : 막대 + 꺾은선 (축 2개) 차트
- table()     : 숫자 서식을 입힌 표 (행을 클릭해 고르는 기능 포함)
- money_roas(): 주별 광고비·매출 막대 + ROAS 꺾은선
"""

# 타입 힌트(list[str], dict | None 같은 표기)를 예전 파이썬에서도 쓸 수 있게 해 주는 줄입니다.
# 프로그램 동작에는 영향이 없습니다.
from __future__ import annotations

import pandas as pd                      # 표(DataFrame)를 다루는 라이브러리
import plotly.graph_objects as go        # Plotly 차트를 직접 하나하나 만드는 도구
import plotly.io as pio                  # Plotly 전체 설정(기본 테마 등)
import streamlit as st                   # 웹 화면을 파이썬으로 만드는 라이브러리
from plotly.subplots import make_subplots  # 축이 2개인 차트처럼 '여러 겹' 차트를 만드는 도구

# 분석 코드는 app 폴더에 있습니다. (FastAPI 버전과 똑같은 코드)
from app import analysis                 # 분석 함수 모음: overview(), channels(), campaigns(), abtest()
from app.data import get_dataset         # 기간에 맞는 데이터만 잘라 주는 함수

# ---------------------------------------------------------------------------
# 색과 글꼴
# ---------------------------------------------------------------------------
# 모든 차트가 같은 색을 쓰도록 이름을 붙여 둡니다.
# 색을 바꾸고 싶으면 여기 한 곳만 고치면 모든 페이지에 적용됩니다.
PRIMARY = "#2563eb"                       # 기본 파란색 (주요 막대)
PRIMARY_SOFT = "rgba(37, 99, 235, 0.25)"  # 연한 파란색 (투명도 25%, 막대 + 선 차트의 막대)
ACCENT = "#ea580c"                        # 주황색 (강조, 꺾은선)
GREEN = "#16a34a"                         # 초록색 (좋은 값)
GRAY = "#9ca3af"                          # 회색 (비교 대상)
RED = "#dc2626"                           # 빨간색 (나쁜 값)

# 차트 글꼴: 앞에서부터 컴퓨터에 있는 글꼴을 씁니다.
# Pretendard가 없으면 맥은 Apple SD Gothic Neo, 윈도우는 맑은 고딕(Malgun Gothic)으로 보입니다.
FONT = '"Pretendard", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif'

# 모든 Plotly 차트의 기본 테마를 '흰 배경 + 옅은 격자'로 정합니다.
pio.templates.default = "plotly_white"


# ---------------------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------------------

def period() -> str:
    """사이드바에서 고른 기간 (dashboard.py가 session_state에 넣어 둠)"""
    # st.session_state는 '화면이 다시 그려져도 사라지지 않는 저장 공간'입니다. (딕셔너리처럼 씀)
    # dashboard.py의 기간 선택 상자에 key="period"를 붙여 두었기 때문에,
    # 사용자가 고른 값이 st.session_state["period"]에 자동으로 들어 있습니다.
    # .get("period", "all"): 값이 아직 없으면 "all"(전체 기간)을 씁니다.
    return st.session_state.get("period", "all")


# @st.cache_data : Streamlit의 '계산 결과 기억하기' 기능입니다. (캐시)
#
#   Streamlit은 사용자가 무언가를 누를 때마다 페이지 코드를 처음부터 끝까지 다시 실행합니다.
#   그때마다 pandas 분석을 새로 하면 화면이 느려지므로,
#   "같은 재료(name, period)로 부른 적이 있으면 계산하지 말고 저번 결과를 돌려줘"라고 표시하는 것입니다.
#   예) _load("campaigns", "3m", "이메일", "")를 처음 부르면 계산 → 결과 저장
#       똑같은 재료로 또 부르면 → 계산 없이 저장된 결과를 바로 돌려줌
#       _load("campaigns", "3m", "SNS광고", "")은 재료가 다르므로 새로 계산
#
#   show_spinner : 처음 계산하는 동안 화면에 보여 줄 '빙글빙글 + 안내 문구'
@st.cache_data(show_spinner="분석하는 중...")
def _load(name: str, period: str, *args) -> dict:
    # getattr(analysis, name) : analysis 모듈에서 name이라는 이름의 함수를 꺼냅니다.
    #   예) name이 "campaigns"이면 analysis.campaigns 함수
    # *args : 개수가 정해지지 않은 '추가 재료'를 한꺼번에 받는 문법
    #   개요·채널·A/B 테스트는 추가 재료가 없고, 캠페인은 (채널, 캠페인 이름)이 필요해서
    #   페이지마다 다른 개수를 받을 수 있게 이렇게 씁니다.
    # 꺼낸 함수에 기간 데이터와 추가 재료를 넣어 실행하고, 결과 dict를 돌려줍니다.
    return getattr(analysis, name)(get_dataset(period), *args)


def load(name: str, *args) -> dict:
    """analysis.py의 함수 이름(과 추가 조건)을 받아, 현재 기간으로 실행한 결과를 돌려줍니다.
    같은 조건을 다시 고르면 계산하지 않고 기억해 둔 결과를 씁니다.
    예) load("campaigns", "이메일", "")  →  analysis.campaigns(데이터, "이메일", "")"""
    # 페이지에서는 ui.load("channels")처럼 이름(과 조건)만 넘기면 됩니다.
    # 기간은 여기서 period()로 알아서 채워 줍니다.
    return _load(name, period(), *args)



# ---------------------------------------------------------------------------
# 글자
# ---------------------------------------------------------------------------

def md(text: str) -> str:
    """분석 결과의 <b>굵게</b> 표시를 마크다운 **굵게**로 바꿉니다.
    마크다운에서 $는 수식 기호라서 앞에 \\를 붙여 그대로 보이게 합니다."""
    # analysis.py는 FastAPI(HTML) 화면용이라 굵은 글씨를 <b>...</b>로 적어 둡니다.
    # Streamlit의 st.markdown은 마크다운 문법을 쓰므로 **...**로 바꿉니다.
    # 또 마크다운에서 $...$는 수학 공식으로 바뀌어 버리므로 \$로 바꿔 '달러 기호 그대로' 보이게 합니다.
    return text.replace("<b>", "**").replace("</b>", "**").replace("$", "\\$")


def header(title: str, subtitle: str) -> None:
    # st.title  : 페이지에서 가장 큰 제목
    st.title(title)
    # st.caption: 작은 회색 글씨 (부제목, 설명)
    st.caption(md(subtitle))


def insights(items: list[str]) -> None:
    # 핵심 발견 문장이 하나도 없으면 상자를 그리지 않고 끝냅니다.
    if not items:
        return
    # st.container(border=True) : 테두리가 있는 상자를 만듭니다.
    # with 블록 안에서 그린 것은 모두 이 상자 안에 들어갑니다.
    with st.container(border=True):
        # 마크다운 글머리표 목록 만들기
        # "\n".join(...) : 문장마다 앞에 "- "를 붙이고 줄바꿈으로 이어 붙임
        #   - 문장1
        #   - 문장2
        st.markdown("**💡 핵심 발견**\n\n" + "\n".join(f"- {md(t)}" for t in items))


def kpis(cards: list[tuple[str, str, str]]) -> None:
    """[(제목, 값, 설명), ...] 을 카드 한 줄로 보여줍니다."""
    # st.columns(4) : 화면을 가로로 4칸으로 나눕니다. 카드 개수만큼 칸을 만듭니다.
    # zip(칸 목록, 카드 목록) : 칸 하나에 카드 하나씩 짝을 지어 줍니다.
    # (label, value, note) : 카드 하나 = (제목, 큰 숫자, 아래 설명) 세 개를 각각 꺼냄
    for col, (label, value, note) in zip(st.columns(len(cards)), cards):
        # col.container(border=True) : 그 칸 안에 테두리 상자(카드)를 만듦
        with col.container(border=True):
            # st.metric : 제목 + 큰 숫자를 보기 좋게 보여 주는 Streamlit 부품
            st.metric(label, value)
            st.caption(md(note))


def note(text: str) -> None:
    """표 아래 용어 설명 상자"""
    # st.info : 파란 배경의 안내 상자. icon으로 앞에 그림 문자를 붙일 수 있습니다.
    st.info(md(text), icon="📘")


# ---------------------------------------------------------------------------
# 차트
# ---------------------------------------------------------------------------

def chart(fig: go.Figure, height: int = 360) -> None:
    # 모든 차트에 똑같이 적용할 모양을 정한 뒤 화면에 그립니다.
    fig.update_layout(
        height=height,                                   # 차트 높이(픽셀)
        margin=dict(l=10, r=10, t=40, b=10),             # 바깥 여백: 왼쪽, 오른쪽, 위, 아래
        font=dict(family=FONT, size=12),                 # 글꼴과 글자 크기
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),  # 범례를 차트 위쪽에 가로로
        hoverlabel=dict(font_family=FONT),               # 마우스를 올렸을 때 뜨는 상자의 글꼴
    )
    # st.plotly_chart : Plotly 차트를 Streamlit 화면에 넣습니다.
    #   width="stretch"                : 차트 너비를 칸 너비에 꽉 차게
    #   config={"displayModeBar": False} : 차트 오른쪽 위의 도구 막대(확대, 저장 등) 숨기기
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def combo(labels: list, bars: list, line: list, bar_name: str, line_name: str,
          bar_prefix: str = "", line_suffix: str = "%", height: int = 360,
          line_color: str = ACCENT) -> None:
    """막대(왼쪽 축) + 꺾은선(오른쪽 축) 차트"""
    # line_color : 꺾은선 색. 따로 정하지 않으면 주황(ACCENT).
    # 단위가 다른 두 값을 한 차트에 그릴 때 씁니다.
    # 예) 매출($)은 수만 단위, 전환율(%)은 한 자리 수 → 축 하나로 그리면 전환율 선이 바닥에 깔려 안 보임
    #     그래서 막대는 왼쪽 축, 선은 오른쪽 축을 따로 씁니다.

    # secondary_y=True : 오른쪽에 두 번째 y축이 있는 차트 틀을 만듭니다.
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # 막대 추가 (왼쪽 축)
    #   marker_color      : 막대 안쪽 색
    #   marker_line_color : 막대 테두리 색
    fig.add_bar(x=labels, y=bars, name=bar_name, marker_color=PRIMARY_SOFT,
                marker_line_color=PRIMARY, marker_line_width=1)

    # 꺾은선 추가 (오른쪽 축: secondary_y=True)
    #   mode="lines+markers" : 선 + 점 같이 그리기
    fig.add_scatter(x=labels, y=line, name=line_name, mode="lines+markers",
                    line=dict(color=line_color), secondary_y=True)

    # x축 값을 '날짜·숫자'가 아니라 '글자 이름'으로 취급합니다.
    # (예: "2025-01"을 날짜로 해석해 눈금을 멋대로 바꾸지 않도록)
    fig.update_xaxes(type="category")

    # 왼쪽 축 모양
    #   tickprefix="$"     : 눈금 숫자 앞에 $ 붙이기
    #   tickformat=","     : 천 단위 쉼표 (10000 → 10,000)
    #   rangemode="tozero" : 축이 항상 0부터 시작 (0이 아닌 곳에서 시작하면 차이가 과장되어 보임)
    fig.update_yaxes(tickprefix=bar_prefix, tickformat=",", rangemode="tozero", secondary_y=False)

    # 오른쪽 축 모양
    #   ticksuffix="%" : 눈금 숫자 뒤에 % 붙이기
    #   showgrid=False : 오른쪽 축의 가로 격자선은 숨기기 (왼쪽 축 격자와 겹쳐 지저분해지지 않게)
    fig.update_yaxes(ticksuffix=line_suffix, rangemode="tozero", showgrid=False, secondary_y=True)

    # 마우스를 올리면 같은 x 위치의 막대 값과 선 값을 상자 하나에 함께 보여 줌
    fig.update_layout(hovermode="x unified")

    # 위에서 만든 공통 모양을 입혀서 화면에 그리기
    chart(fig, height)


# ---------------------------------------------------------------------------
# 표
# ---------------------------------------------------------------------------

def table(df: pd.DataFrame, fmt: dict[str, str] | None = None,
          good: dict[str, pd.Series] | None = None, bad: dict[str, pd.Series] | None = None,
          height: int | None = None, select_key: str | None = None) -> int | None:
    """
    fmt  : {"열 이름": "{:,}"} 처럼 열마다 숫자 서식
    good : {"열 이름": True/False 목록} - True인 칸을 초록 글씨로 강조
    bad  : 같은 방식, 빨간 글씨로 강조
    select_key : 값을 주면 행을 클릭해 고를 수 있고, 고른 행 번호를 돌려줌
    """
    # 숫자 서식 예시 (파이썬 format 문법)
    #   "{:,}"     : 12345    → 12,345
    #   "{:.1f}%"  : 12.345   → 12.3%
    #   "${:,.0f}" : 1234.5   → $1,235
    #
    # df.style : pandas의 '표 꾸미기' 기능(Styler). 데이터는 그대로 두고 보이는 모양만 바꿉니다.
    #   그래서 표 머리를 눌러 정렬하면 글자가 아니라 원래 숫자 기준으로 정렬됩니다.
    # na_rep="" : 빈 값(NaN)은 "nan" 대신 빈칸으로 보여 주기
    styler = df.style.format(fmt or {}, na_rep="")

    # (강조할 열 목록, 글자색) 짝 두 개: 초록(좋음), 빨강(나쁨)
    marks = [(good or {}, "#16a34a"), (bad or {}, "#dc2626")]
    for cols, color in marks:
        for col, mask in cols.items():
            # styler.apply : 열 하나(subset=[col])의 칸마다 CSS 스타일 글자를 정해 줍니다.
            #   mask의 값이 True인 칸 → "color:초록;font-weight:700" (색 + 굵게)
            #   False인 칸          → "" (꾸미지 않음)
            # m=list(mask), c=color 처럼 기본값으로 넘기는 이유:
            #   반복문 안에서 lambda를 만들면, 나중에 실행될 때 '마지막 반복의 값'을 보게 되는 파이썬의 특징이 있어서
            #   지금 반복의 값을 lambda 안에 붙잡아 두기 위함입니다.
            styler = styler.apply(
                lambda s, m=list(mask), c=color: [f"color:{c};font-weight:700" if x else "" for x in m],
                subset=[col],
            )

    # st.dataframe은 기본으로 10줄 정도 높이만 보여 주고 나머지는 스크롤해야 합니다.
    # 줄이 10개가 넘으면 모든 줄이 한 번에 보이도록 높이를 계산해 줍니다.
    #   한 줄 높이 약 35px × (데이터 줄 수 + 머리 1줄) + 테두리 3px
    if height is None and len(df) > 10:
        height = 35 * (len(df) + 1) + 3  # 10줄이 넘으면 모든 줄이 보이도록 높이를 늘림

    # height가 정해졌을 때만 st.dataframe에 넘기기 위해 dict로 준비합니다.
    # **kwargs : dict의 내용을 "height=값" 형태의 인자로 풀어서 넘김 (비어 있으면 아무것도 안 넘김)
    kwargs = {"height": height} if height else {}

    # st.dataframe : 정렬·스크롤이 되는 표
    #   hide_index=True : 왼쪽의 0, 1, 2… 행 번호 숨기기
    #   width="stretch" : 표 너비를 칸 너비에 꽉 차게

    # (1) 행 고르기 기능이 필요 없는 표: 그냥 그리고 끝
    if not select_key:
        st.dataframe(styler, hide_index=True, width="stretch", **kwargs)
        return None

    # (2) 행을 클릭해서 고를 수 있는 표
    #   key=select_key           : 표마다 다른 이름표. 같은 페이지에 고르는 표가 여러 개여도 헷갈리지 않게
    #   on_select="rerun"        : 행을 고르면 페이지를 다시 실행해서, 고른 결과를 코드에서 쓸 수 있게
    #   selection_mode="single-row" : 한 번에 한 행만 고르기 (표 왼쪽에 체크 상자가 생김)
    # 이렇게 그리면 st.dataframe이 '고른 결과(event)'를 돌려줍니다.
    event = st.dataframe(styler, hide_index=True, width="stretch", key=select_key,
                         on_select="rerun", selection_mode="single-row", **kwargs)
    # event.selection.rows : 고른 행 번호 목록. 예) 세 번째 행을 고르면 [2] (0부터 셈)
    rows = event.selection.rows
    # 고른 행이 있으면 그 번호를, 없으면 None을 돌려줍니다.
    # 페이지에서는 "if picked is not None:"으로 골랐는지 확인합니다.
    return rows[0] if rows else None


def money_roas(w: dict, height: int = 360) -> None:
    """주별 광고비·매출(막대) + ROAS(꺾은선) 차트. w는 analysis.weekly()의 결과"""
    # w = {"labels": ["06/01", "06/08", ...],  ← 주 시작일(월요일)
    #      "cost": [주별 광고비], "revenue": [주별 매출], "roas": [주별 ROAS %], ...}
    # 개요 페이지와 캠페인 페이지에서 똑같이 쓰므로 여기에 함수로 만들어 둡니다.

    # 오른쪽에 두 번째 y축이 있는 차트 틀
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    # 막대 두 개를 나란히: 광고비(회색), 매출(파랑) → 왼쪽 축($)
    #   매출 막대가 광고비 막대보다 몇 배 높은지가 곧 ROAS입니다.
    fig.add_bar(x=w["labels"], y=w["cost"], name="광고비($)", marker_color=GRAY)
    fig.add_bar(x=w["labels"], y=w["revenue"], name="매출($)", marker_color=PRIMARY)
    # ROAS 선(주황) → 오른쪽 축(%)
    fig.add_scatter(x=w["labels"], y=w["roas"], name="ROAS(%)", mode="lines+markers",
                    line=dict(color=ACCENT), secondary_y=True)
    # x축: "06/01" 같은 글자를 날짜로 해석하지 않게 category로, 축 제목도 붙임
    fig.update_xaxes(type="category", title="주 시작일")
    # 왼쪽 축: $와 천 단위 쉼표, 0부터 시작
    fig.update_yaxes(tickprefix="$", tickformat=",", rangemode="tozero", secondary_y=False)
    # 오른쪽 축: % 표시, 0부터 시작, 격자선 숨김
    fig.update_yaxes(ticksuffix="%", rangemode="tozero", showgrid=False, secondary_y=True)
    # 마우스를 올리면 그 주의 광고비·매출·ROAS를 한 상자에
    fig.update_layout(hovermode="x unified")
    chart(fig, height)
