import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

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


def chart_sido(f, nat_per_10k):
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
    fig.add_hline(
        y=nat_per_10k,
        line_dash="dash",
        line_color="royalblue",
        annotation_text=f"전국 평균 ({nat_per_10k:.2f}개)",
        annotation_position="top right"
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig


def chart_corr(f, nat_old_rate, nat_per_10k):
    """[근거 2] 시·군·구별 고령인구 비율 vs 인구 1만 명당 약국 수 상관 산점도 (전국 평균 기준선 포함)"""
    sg = f[["병합키", "시도", "시군구", "고령인구비율", "인구_1만명당_약국수", "지역유형"]].drop_duplicates()

    # 선택 조건 내 상관계수 계산 (시군구 2곳 이상일 때 표시)
    if len(sg) >= 2 and sg["고령인구비율"].nunique() > 1 and sg["인구_1만명당_약국수"].nunique() > 1:
        r_val = sg["고령인구비율"].corr(sg["인구_1만명당_약국수"])
        title_str = f"② 시·군·구별 고령인구 비율과 1만 명당 약국 수 관계 (r = {r_val:.2f})"
    else:
        title_str = "② 시·군·구별 고령인구 비율과 1만 명당 약국 수 관계"

    fig = px.scatter(
        sg,
        x="고령인구비율",
        y="인구_1만명당_약국수",
        color="지역유형",
        hover_name="병합키",
        title=title_str,
        labels={
            "고령인구비율": "고령인구 비율(%)",
            "인구_1만명당_약국수": "인구 1만 명당 약국 수(개)",
            "지역유형": "지역 유형"
        }
    )

    # [피드백 반영] 전국 평균 기준선 2개 추가 → 4개 구역으로 나누어 취약 구역(우하단) 직관적 식별
    fig.add_vline(
        x=nat_old_rate,
        line_dash="dash",
        line_color="crimson",
        annotation_text=f"전국 평균 고령비율 ({nat_old_rate:.1f}%)",
        annotation_position="top right"
    )
    fig.add_hline(
        y=nat_per_10k,
        line_dash="dash",
        line_color="royalblue",
        annotation_text=f"전국 평균 약국 수 ({nat_per_10k:.2f}개)",
        annotation_position="bottom right"
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig


def chart_urban(f):
    """[근거 3] 도시 중심 vs 농촌 중심 지역유형별 약국 접근성 분포 박스플롯"""
    sg = f[["병합키", "지역유형", "인구_1만명당_약국수"]].drop_duplicates()
    # [결측 처리] 도시지역 인구비율 결측(인천 신설구 4곳 등)은 도농 유형 비교에서 제외
    sg = sg[sg["지역유형"].isin(["도시 중심(50% 이상)", "농촌 중심(50% 미만)"])]

    if len(sg) == 0:
        fig = go.Figure()
        fig.add_annotation(
            text="선택한 조건에 도시/농촌 지역 유형 비교 대상이 없습니다.",
            x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False
        )
        fig.update_layout(xaxis=dict(visible=False), yaxis=dict(visible=False), height=380)
        return fig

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

# --- [구역 D] 중단 근거 차트 (3개 이내 원칙 유지) ---
c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(chart_sido(filtered_df, nat_per_10k), width="stretch")
with c2:
    st.plotly_chart(chart_corr(filtered_df, nat_old_rate, nat_per_10k), width="stretch")

st.plotly_chart(chart_urban(filtered_df), width="stretch")
st.caption("※ 데이터 한계 안내: 2025년 도시지역 인구 통계에 미반영된 2026년 인천 신설구 4곳(서해구·검단구·제물포구·영종구, 329행·1.27%)은 임의 추정 대신 결측(NaN)으로 유지하여 지역 유형(도시 vs 농촌) 비교에서 제외했습니다.")

# --- [구역 E] 하단 데이터 보기 (접기: 취약 시군구 순위 + 개별 약국 목록) ---
with st.expander("📋 취약 시·군·구 순위(TOP 15) 및 필터링된 데이터 보기"):
    st.write(f"현재 선택된 조건의 운영 약국 수: **{len(filtered_df):,}건** (시·군·구 **{filtered_df['병합키'].nunique()}곳**)")

    sg_table = (
        filtered_df[["시도", "시군구", "고령인구비율", "전체인구", "시군구_약국수", "인구_1만명당_약국수", "지역유형"]]
        .drop_duplicates()
        .sort_values("인구_1만명당_약국수", ascending=True)
        .reset_index(drop=True)
    )
    sg_table.index = sg_table.index + 1

    tab1, tab2, tab3 = st.tabs([
        "🚨 고령화 대비 약국 부족 취약 TOP 15",
        "📊 선택 시·군·구 전체 (약국 수 적은 순)",
        "💊 개별 약국 목록 (상위 500건)"
    ])

    with tab1:
        # 전국 평균 고령비율 이상이면서 1만 명당 약국 수가 가장 적은 시군구 TOP 15
        vul_df = sg_table[sg_table["고령인구비율"] >= nat_old_rate].head(15).reset_index(drop=True)
        vul_df.index = vul_df.index + 1
        st.caption(f"기준: 고령인구 비율 전국 평균({nat_old_rate:.1f}%) 이상 시·군·구 중 인구 1만 명당 약국 수가 가장 적은 순")
        if len(vul_df) > 0:
            st.dataframe(vul_df, width="stretch")
        else:
            st.info("현재 필터 조건에는 전국 평균 고령인구 비율 이상인 시·군·구가 없습니다.")

    with tab2:
        st.dataframe(sg_table, width="stretch")

    with tab3:
        display_cols = ["시도", "시군구", "사업장명", "고령인구비율", "전체인구", "시군구_약국수", "인구_1만명당_약국수", "지역유형", "통합주소"]
        st.dataframe(filtered_df[display_cols].head(500), width="stretch")
