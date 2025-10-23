import io, os, pandas as pd, streamlit as st, altair as alt

st.set_page_config(page_title="군산 새만금단지 입주기업 분석(웹수집)", layout="wide")
st.title("군산 새만금단지 9개 공구별 · 연도별 입주기업 분석")
st.caption("CSV 업로드 • 샘플 데이터 • 웹에서 최신 자료 불러오기 • 공구별 상세/누적/중복제거/연도비교")

@st.cache_data
def load_sample():
    return pd.read_csv("sample_data.csv")

def validate_columns(df: pd.DataFrame):
    required = {"공구", "입주연도", "업체명"}
    missing = required - set(df.columns)
    if missing:
        st.error(f"다음 컬럼이 필요합니다: {', '.join(missing)}")
        return False
    try:
        df["입주연도"] = pd.to_numeric(df["입주연도"], errors="coerce").astype("Int64")
    except Exception:
        st.error("`입주연도`는 숫자여야 합니다.")
        return False
    df["공구"] = df["공구"].astype(str)
    df["업체명"] = df["업체명"].astype(str)
    return True

def normalize(df):
    import numpy as np
    if df.empty: return df
    df["공구"] = (df["공구"].astype(str).str.replace(r"[^0-9]", "", regex=True))
    df = df[df["공구"].str.len()>0].copy()
    df["공구"] = df["공구"].astype(int).astype(str) + "공구"
    df["입주연도"] = pd.to_numeric(df["입주연도"], errors="coerce").astype("Int64")
    df["업체명"] = df["업체명"].astype(str).str.strip()
    return df

def fetch_latest_from_web():
    st.info("공식 사이트에서 첨부파일을 탐색 후 PDF/엑셀 표를 추출합니다. (HWP는 변환 필요)")
    from scripts.fetch_latest import run_fetch
    from scripts.parsers import parse_pdf_with_tabula, parse_excel
    import tempfile

    tmpdir = tempfile.mkdtemp()
    paths = run_fetch(tmpdir)
    frames = []
    for p in paths:
        low = p.lower()
        if low.endswith(".pdf"):
            try:
                df = parse_pdf_with_tabula(p)
            except Exception as e:
                st.warning(f"PDF 파싱 실패: {os.path.basename(p)} ({e})")
                df = None
        elif low.endswith((".xlsx",".xls")):
            df = parse_excel(p)
        elif low.endswith(".hwp"):
            st.warning(f"HWP는 자동 파싱 불가: {os.path.basename(p)} — 변환 후 CSV/엑셀 업로드 필요")
            df = None
        else:
            df = None
        if df is not None and not df.empty:
            frames.append(df)
    if not frames:
        st.stop()
    raw = pd.concat(frames, ignore_index=True)
    return raw

with st.sidebar:
    st.header("데이터 입력")
    uploaded = st.file_uploader("CSV 업로드 (공구, 입주연도, 업체명)", type=["csv"])
    col1, col2 = st.columns(2)
    use_sample = col1.checkbox("샘플 데이터", value=not bool(uploaded))
    fetch_now = col2.button("🌐 웹에서 최신 자료 불러오기")

    df = None
    if fetch_now:
        try:
            df = fetch_latest_from_web()
            st.success("웹 자료 수집 완료")
        except Exception as e:
            st.error(f"웹 수집 실패: {e}")
            st.stop()
    elif uploaded is not None:
        df = pd.read_csv(uploaded)
    elif use_sample:
        df = load_sample()

    if df is None:
        st.info("CSV를 업로드하거나 샘플 데이터를 선택하거나, '웹에서 최신 자료 불러오기'를 눌러주세요.")
        st.stop()

    df = normalize(df)
    if not validate_columns(df):
        st.stop()
    st.success("데이터 준비 완료")

# 필터
with st.expander("🔍 필터", expanded=True):
    all_gonggu = sorted(df["공구"].dropna().unique().tolist())
    sel_gonggu = st.multiselect("공구 선택", options=all_gonggu, default=all_gonggu)
    min_year, max_year = int(df["입주연도"].min()), int(df["입주연도"].max())
    year_range = st.slider("연도 범위", min_value=min_year, max_value=max_year, value=(min_year, max_year), step=1)
    text_query = st.text_input("업체명 검색(포함 일치)", "")

mask = df["공구"].isin(sel_gonggu) & df["입주연도"].between(year_range[0], year_range[1])
if text_query.strip():
    mask = mask & df["업체명"].str.contains(text_query.strip(), case=False, na=False)

fdf = df[mask].copy()

# ==== 탭 ====
tab1, tab2 = st.tabs(["📊 전체 요약", "📍 공구별 상세 / 통계"])

with tab1:
    yearly = (
        fdf.groupby(["입주연도"])
        .agg(입주기업수=("업체명", "count"))
        .reset_index()
        .sort_values("입주연도")
    )
    left, right = st.columns([1.1,1])
    with left:
        st.subheader("연도별 입주 기업 수 (전체)")
        if not yearly.empty:
            chart = (
                alt.Chart(yearly)
                .mark_bar()
                .encode(
                    x=alt.X("입주연도:O", title="연도", sort=None),
                    y=alt.Y("입주기업수:Q", title="기업 수"),
                    tooltip=["입주연도", "입주기업수"]
                )
                .properties(height=380)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("해당 조건에 맞는 데이터가 없습니다.")
    with right:
        st.subheader("요약")
        st.metric("표시 중인 공구 수", len(sel_gonggu))
        st.metric("표시 중 연도 범위", f"{year_range[0]}–{year_range[1]}")
        st.metric("표시 중 총 기업 수", int(fdf.shape[0]))
    st.divider()
    st.subheader("피벗테이블 (공구 × 연도)")
    pivot = pd.pivot_table(
        fdf, index="공구", columns="입주연도", values="업체명", aggfunc="count", fill_value=0
    ).sort_index()
    st.dataframe(pivot, use_container_width=True)
    st.subheader("다운로드")
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            "집계 결과(CSV) 다운로드 - 연도별 합계(전체)",
            data=yearly.to_csv(index=False).encode("utf-8-sig"),
            file_name="yearly_counts_overview.csv", mime="text/csv",
        )
    with col2:
        csv_bytes = pivot.reset_index().to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "피벗테이블(CSV) 다운로드 - 공구×연도(전체)",
            data=csv_bytes, file_name="pivot_counts_overview.csv", mime="text/csv",
        )

with tab2:
    st.subheader("공구별 상세 조회 및 통계")
    colS, colT = st.columns([1,1])
    with colS:
        sel_single = st.selectbox("상세 조회할 공구", options=all_gonggu, index=0, key="sel_single")
    with colT:
        use_unique = st.checkbox("중복 기업 제거(고유 기업 수로 집계)", value=False)

    gdf = fdf[fdf["공구"] == sel_single].copy()

    # 집계 함수 선택
    aggfunc = (lambda s: s.nunique()) if use_unique else (lambda s: s.count())
    label = "고유기업수" if use_unique else "입주기업수"

    gy = (
        gdf.groupby("입주연도")
        .agg(**{label: ("업체명", aggfunc)})
        .reset_index()
        .sort_values("입주연도")
    )

    colA, colB = st.columns([1.2,1])
    with colA:
        st.markdown(f"### {sel_single} · 연도별 {'고유 기업 수' if use_unique else '입주 기업 수'}")
        if not gy.empty:
            chart = (
                alt.Chart(gy)
                .mark_bar()
                .encode(
                    x=alt.X("입주연도:O", title="연도", sort=None),
                    y=alt.Y(f"{label}:Q", title="기업 수"),
                    tooltip=["입주연도", label]
                )
                .properties(height=320)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("선택한 공구에 해당하는 데이터가 없습니다.")

        # 누적합 라인
        if not gy.empty:
            gy["누적합"] = gy[label].cumsum()
            st.markdown("#### 누적 합계(라인)")
            line = (
                alt.Chart(gy)
                .mark_line(point=True)
                .encode(
                    x=alt.X("입주연도:O", title="연도", sort=None),
                    y=alt.Y("누적합:Q", title="누적 기업 수"),
                    tooltip=["입주연도", "누적합"]
                )
                .properties(height=220)
            )
            st.altair_chart(line, use_container_width=True)

    with colB:
        st.markdown("### 상세 리스트")
        if not gdf.empty:
            show_cols = ["입주연도","업체명"]
            if use_unique:
                # 고유 업체명 기준으로 연도별 첫 등장만 표시하고 싶을 때는 아래 주석 해제 가능
                # gdf = gdf.sort_values(["업체명","입주연도"]).drop_duplicates(["업체명"])
                pass
            st.dataframe(gdf[show_cols].sort_values(show_cols), use_container_width=True)
            st.download_button(
                "이 공구 데이터(CSV) 다운로드",
                data=gdf.sort_values(show_cols).to_csv(index=False).encode("utf-8-sig"),
                file_name=f"{sel_single}_detail.csv", mime="text/csv",
            )
        else:
            st.info("표시할 항목이 없습니다.")

    st.divider()
    st.markdown("### 특정 연도 비교")
    if not gy.empty:
        years = gy["입주연도"].dropna().astype(int).tolist()
        c1, c2, c3 = st.columns([1,1,1])
        with c1:
            base_year = st.selectbox("기준 연도", options=years, index=0, key="base_year")
        with c2:
            compare_year = st.selectbox("비교 연도", options=years, index=min(1, len(years)-1), key="compare_year")
        with c3:
            show_prev_delta = st.checkbox("전년 대비도 함께 보기", value=True)

        base_val = int(gy.loc[gy["입주연도"]==base_year, label].iloc[0]) if base_year in years else 0
        cmp_val = int(gy.loc[gy["입주연도"]==compare_year, label].iloc[0]) if compare_year in years else 0
        delta = cmp_val - base_val

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric(f"{base_year}년 {('고유' if use_unique else '입주')} 수", base_val)
        with m2:
            st.metric(f"{compare_year}년 {('고유' if use_unique else '입주')} 수", cmp_val, delta=delta)
        with m3:
            total = gy[label].sum()
            st.metric("선택 공구 총합", int(total))

        if show_prev_delta:
            # 전년 대비 변화를 표로
            gy2 = gy.copy()
            gy2["전년대비"] = gy2[label] - gy2[label].shift(1)
            st.markdown("#### 전년 대비 변화")
            st.dataframe(gy2.fillna(0).astype({label:int, "전년대비":"Int64"}), use_container_width=True)

st.caption("HWP만 제공될 경우 자동 파싱이 제한될 수 있습니다. 변환된 PDF/엑셀/CSV를 업로드하면 바로 분석할 수 있습니다.")
