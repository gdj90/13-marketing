"""
마케팅·광고 데이터 분석 대시보드 (Streamlit)

실행:
    streamlit run dashboard.py
브라우저가 자동으로 열립니다. (안 열리면 http://localhost:8501)

이 파일은 모든 페이지의 공통 틀입니다.
- 왼쪽 메뉴(페이지 목록)와 기간 선택을 만들고
- 고른 페이지 파일(views/*.py)을 실행합니다.

[Streamlit이 화면을 그리는 방식 - 꼭 알아 둘 것]
Streamlit은 사용자가 무언가를 누르거나 고를 때마다
이 파일을 '처음부터 끝까지 다시 실행'해서 화면을 새로 그립니다.
  1) 이 파일(dashboard.py)이 위에서부터 실행되면서 메뉴와 사이드바를 그리고
  2) 맨 마지막 줄 nav.run()이 지금 고른 페이지 파일(views/○○.py)을 실행합니다.
그래서 페이지 파일은 "위에서 아래로 화면에 놓을 것을 순서대로 적은 대본"처럼 읽으면 됩니다.
"""

import streamlit as st  # 웹 화면을 파이썬 코드만으로 만드는 라이브러리. 보통 st라는 짧은 이름으로 부릅니다.

# app/data.py에서 두 가지를 가져옵니다.
#   PERIODS     : 기간 선택 메뉴 목록. [("all", "전체 기간", None), ("3m", "최근 3개월", 3), ("1m", "최근 1개월", 1)]
#   get_dataset : 기간 값("3m" 등)을 주면 그 기간의 광고 데이터만 잘라서 돌려주는 함수
from app.data import PERIODS, get_dataset

# ---------------------------------------------------------------------------
# 1. 페이지 기본 설정 (반드시 다른 st 명령보다 먼저 실행해야 합니다)
# ---------------------------------------------------------------------------
#   page_title : 브라우저 탭에 보이는 제목
#   page_icon  : 브라우저 탭에 보이는 작은 그림
#   layout="wide" : 화면 가운데 좁게 모으지 않고 가로로 넓게 씀 (대시보드는 넓은 게 보기 좋음)
st.set_page_config(page_title="광고 데이터 분석", page_icon="◆", layout="wide")

# ---------------------------------------------------------------------------
# 2. 페이지(메뉴) 목록 만들기
# ---------------------------------------------------------------------------
# st.Page(파일 경로, title=메뉴 이름, icon=메뉴 아이콘)
#   - 파일 경로 : 그 메뉴를 눌렀을 때 실행할 파이썬 파일
#   - icon      : ":material/아이콘이름:" 형식으로 구글 머티리얼 아이콘을 쓸 수 있습니다.
#                 (fonts.google.com/icons 에서 이름 검색)
#   - default=True : 처음 접속했을 때 보여 줄 페이지
# 새 페이지를 만들려면 views 폴더에 파일을 만들고, 이 목록에 한 줄 추가하면 됩니다.
pages = [
    st.Page("views/overview.py", title="개요", icon=":material/dashboard:", default=True),
    st.Page("views/channels.py", title="채널", icon=":material/hub:"),
    st.Page("views/campaigns.py", title="캠페인", icon=":material/campaign:"),
    st.Page("views/abtest.py", title="A/B 테스트", icon=":material/science:"),
]

# st.navigation(페이지 목록) : 왼쪽 사이드바 맨 위에 메뉴를 만들고,
# 사용자가 지금 고른 페이지가 무엇인지 기억해 둡니다. (실행은 맨 아래 nav.run()에서)
nav = st.navigation(pages)

# ---------------------------------------------------------------------------
# 3. 사이드바: 제목과 기간 선택 (모든 페이지에 똑같이 보임)
# ---------------------------------------------------------------------------
# with st.sidebar: 블록 안에서 그린 것은 왼쪽 사이드바에 놓입니다.
with st.sidebar:
    # st.markdown : 마크다운 문법으로 글자 쓰기. "### "는 제목 크기(작은 제목)
    st.markdown("### ◆ 광고 데이터 분석")
    st.caption("클릭에서 구매까지 · 실습용 가상 데이터")

    # 기간 선택 상자 만들기
    # labels : {"all": "전체 기간", "3m": "최근 3개월", "1m": "최근 1개월"} 모양의 딕셔너리
    #   PERIODS의 각 항목 (값, 이름, 개월 수) 중 앞의 두 개만 씁니다. (_는 '안 쓰는 값'이라는 뜻)
    labels = {value: label for value, label, _ in PERIODS}

    # st.selectbox(제목, 고를 값 목록, ...) : 펼쳐서 하나를 고르는 상자
    #   list(labels)        : 실제로 고르는 값 → ["all", "3m", "1m"]
    #   format_func=labels.get : 화면에는 값 대신 이름("최근 3개월")을 보여 줌
    #   key="period"        : 고른 값을 st.session_state["period"]에 자동 저장
    #                         → 다른 페이지(ui.py의 period())에서 이 값을 꺼내 씁니다.
    #                         → 페이지를 옮겨 다녀도 고른 기간이 유지됩니다.
    st.selectbox("기간", list(labels), format_func=labels.get, key="period")

    # 고른 기간의 데이터를 불러와서, 실제 날짜 범위를 보여 줍니다.
    try:
        ds = get_dataset(st.session_state.period)
    except FileNotFoundError as e:
        # data 폴더에 CSV가 없으면 여기로 옵니다.
        # st.error : 빨간 경고 상자 / st.stop() : 여기서 실행을 멈추고 아래(페이지)는 그리지 않음
        st.error(str(e))
        st.stop()
    # f"{날짜:%Y-%m-%d}" : 날짜를 2026-11-30 모양 글자로 바꾸기
    st.caption(f"{ds.start:%Y-%m-%d} ~ {ds.end:%Y-%m-%d}")

# ---------------------------------------------------------------------------
# 4. 지금 고른 페이지 실행
# ---------------------------------------------------------------------------
# 메뉴에서 고른 views/○○.py 파일을 실행해서 오른쪽 본문을 그립니다.
nav.run()
