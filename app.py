import streamlit as st
import pandas as pd
import plotly.express as px

# ==========================================
# 1. 페이지 기본 설정 (반드시 맨 처음에 위치)
# ==========================================
st.set_page_config(
    page_title="전국 지역별 약국 분포와 노령인구 비율 비교",
    page_icon="💊",
    layout="wide"
)


# ==========================================
# 2. 데이터 불러오기 (st.cache_data 캐싱 적용)
# ==========================================
@st.cache_data
def load_data():
    df = pd.read_csv("merged.csv", encoding="utf-8-sig")
    return df


# ==========================================
# 3. 대시보드 핵심 함수 정의 (필터 · KPI · 차트)
# ==========================================
def filter_data(df, sido_list=None, old_range=None, urban_type="전체"):
    """사이드바 필터 조건에 맞게 데이터를 걸러내는 함수"""
    f = df.copy()
    if sido_list is not None and len(sido_list) > 0:
        f = f[f["시도"].isin(sido_list)]
    if old_range is not None and len(old_range) == 2:
        f = f[(f["고령인구비율"] >= old_range[0]) & (f["고령인구비율"] <= old_range[1])]
    if urban_type and urban_type != "전체":
        f = f[f["지역유형"] == urban_type]
    return f


def kpi(f):
    """필터링된 데이터의 핵심 지표(총 약국 수, 평균 고령인구 비율, 1만 명당 약국 수) 계산"""
    if f is None or len(f) == 0:
        return 0, 0.0, 0.0

    total_ph = int(len(f))
    sg = f[["병합키", "고령인구수", "전체인구"]].drop_duplicates()
    total_pop = sg["전체인구"].sum()
    old_pop = sg["고령인구수"].sum()

    if total_pop <= 0:
        return total_ph, 0.0, 0.0

    old_rate = round((old_pop / total_pop) * 100, 1)
    ph_per_10k = round((total_ph / total_pop) * 10000, 2)
    return total_ph, old_rate, ph_per_10k


def chart_sido(f):
    """[근거 1] 시·도별 인구 1만 명당 평균 약국 수 및 고령인구 비율 막대그래프"""
    sg = f[["병합키", "시도", "고령인구비율", "인구_1만명당_약국수"]].drop_duplicates()
    grp = sg.groupby("시도", as_index=False).agg(
        평균_1만명당약국수=("인구_1만명당_약국수", "mean"),
        평균고령비율=("고령인구비율", "mean")
    ).sort_values("평균_1만명당약국수", ascending=False)

    fig = px.bar(
        grp,
        x="시도",
        y="평균_1만명당약국수",
        color="평균고령비율",
        title="① 시·도별 인구 1만 명당 평균 약국 수 (색상: 고령비율)",
        labels={
            "시도": "시·도",
            "평균_1만명당약국수": "인구 1만 명당 약국 수(개)",
            "평균고령비율": "고령비율(%)"
        },
        color_continuous_scale="OrRd"
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig


def chart_corr(f):
    """[근거 2] 시·군·구별 고령인구 비율 vs 인구 1만 명당 약국 수 상관 산점도"""
    sg = f[["병합키", "시도", "시군구", "고령인구비율", "인구_1만명당_약국수", "지역유형"]].drop_duplicates()
    fig = px.scatter(
        sg,
        x="고령인구비율",
        y="인구_1만명당_약국수",
        color="지역유형",
        hover_name="병합키",
        title="② 시·군·구별 고령인구 비율과 1만 명당 약국 수 관계",
        labels={
            "고령인구비율": "고령인구 비율(%)",
            "인구_1만명당_약국수": "인구 1만 명당 약국 수(개)",
            "지역유형": "지역 유형"
        }
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig


def chart_urban(f):
    """[근거 3] 도시 중심 vs 농촌 중심 지역유형별 약국 접근성 분포 박스플롯"""
    sg = f[["병합키", "지역유형", "인구_1만명당_약국수"]].drop_duplicates()
    fig = px.box(
        sg,
        x="지역유형",
        y="인구_1만명당_약국수",
        color="지역유형",
        points="all",
        hover_name="병합키",
        title="③ 지역 유형(도시 vs 농촌)별 인구 1만 명당 약국 수 분포 비교",
        labels={
            "지역유형": "지역 유형",
            "인구_1만명당_약국수": "인구 1만 명당 약국 수(개)"
        }
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20), showlegend=False)
    return fig


# ==========================================
# 4. 메인 화면 실행 블록
# ==========================================
df = load_data()

st.title("💊 고령인구 비율이 높은 지역일수록 인구 1만 명당 약국 수는 더 적을까?")
st.caption("출처: 행정안전부 LOCALDATA(전국 약국 인허가 현황) · 통계청 KOSIS(2026.10 고령인구비율, 2025 도시지역 인구현황)")

# --- [구역 A] 사이드바 필터 ---
st.sidebar.header("🔍 분석 조건 필터")

sido_options = sorted(df["시도"].dropna().unique().tolist())
selected_sido = st.sidebar.multiselect(
    "1. 시·도 선택 (미선택 시 전체)",
    options=sido_options,
    default=[]
)

min_old = float(df["고령인구비율"].min())
max_old = float(df["고령인구비율"].max())
selected_old_range = st.sidebar.slider(
    "2. 고령인구 비율 범위(%)",
    min_value=min_old,
    max_value=max_old,
    value=(min_old, max_old),
    step=0.5
)

urban_options = ["전체", "도시 중심(50% 이상)", "농촌 중심(50% 미만)"]
selected_urban = st.sidebar.selectbox(
    "3. 지역 유형 선택",
    options=urban_options,
    index=0
)

# 필터 적용
filtered_df = filter_data(
    df,
    sido_list=selected_sido,
    old_range=selected_old_range,
    urban_type=selected_urban
)

# --- [구역 B] 빈 데이터(0행) 예외 처리 ---
if len(filtered_df) == 0:
    st.warning("⚠️ 선택한 필터 조건에 해당하는 데이터가 없습니다. 왼쪽 사이드바에서 조건을 넓혀 주세요.")
    st.stop()

# --- [구역 C] 상단 KPI 3개 ---
nat_ph, nat_old_rate, nat_per_10k = kpi(df)
cur_ph, cur_old_rate, cur_per_10k = kpi(filtered_df)

col1, col2, col3 = st.columns(3)
col1.metric(
    label="총 운영 약국 수",
    value=f"{cur_ph:,}개",
    delta=f"전국 대비 {cur_ph - nat_ph:,}개" if cur_ph != nat_ph else "전국 전체"
)
col2.metric(
    label="평균 고령인구 비율",
    value=f"{cur_old_rate:.1f}%",
    delta=f"{cur_old_rate - nat_old_rate:+.1f}%p (전국 {nat_old_rate:.1f}%)",
    delta_color="inverse"
)
col3.metric(
    label="인구 1만 명당 약국 수",
    value=f"{cur_per_10k:.2f}개",
    delta=f"{cur_per_10k - nat_per_10k:+.2f}개 (전국 {nat_per_10k:.2f}개)"
)

st.divider()

# --- [구역 D] 중단 근거 차트 ---
c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(chart_sido(filtered_df), width="stretch")
with c2:
    st.plotly_chart(chart_corr(filtered_df), width="stretch")

st.plotly_chart(chart_urban(filtered_df), width="stretch")

# --- [구역 E] 하단 데이터 보기 (접기) ---
with st.expander("📋 필터링된 시·군·구 및 약국 데이터 보기"):
    st.write(f"현재 선택된 조건의 운영 약국 수: **{len(filtered_df):,}건** (시·군·구 **{filtered_df['병합키'].nunique()}곳**)")
    display_cols = ["시도", "시군구", "사업장명", "고령인구비율", "전체인구", "시군구_약국수", "인구_1만명당_약국수", "지역유형", "통합주소"]
    st.dataframe(filtered_df[display_cols].head(500), width="stretch")
