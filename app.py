import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

st.set_page_config(page_title="국내 주식 대시보드", page_icon="📈", layout="wide")

st.markdown("""
<style>
.metric-card {
    background-color: #1e1e2e;
    border-radius: 10px;
    padding: 15px;
    border: 1px solid #313244;
}
.up { color: #f38ba8; }
.down { color: #89dceb; }
</style>
""", unsafe_allow_html=True)

STOCKS = {
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "삼성바이오로직스": "207940.KS",
    "현대차": "005380.KS",
    "기아": "000270.KS",
    "셀트리온": "068270.KS",
    "POSCO홀딩스": "005490.KS",
    "NAVER": "035420.KS",
    "KB금융": "105560.KS",
    "삼성SDI": "006400.KS",
    "LG화학": "051910.KS",
    "카카오": "035720.KS",
    "신한지주": "055550.KS",
    "하나금융지주": "086790.KS",
    "현대모비스": "012330.KS",
    "삼성물산": "028260.KS",
    "LG전자": "066570.KS",
    "SK텔레콤": "017670.KS",
    "롯데케미칼": "011170.KS",
}

PERIOD_MAP = {
    "1개월": "1mo",
    "3개월": "3mo",
    "6개월": "6mo",
    "1년": "1y",
    "5년": "5y",
}


@st.cache_data(ttl=3600)
def load_history(ticker: str, period: str) -> pd.DataFrame:
    return yf.Ticker(ticker).history(period=period)


@st.cache_data(ttl=3600)
def load_all_summary(period: str, stock_keys: tuple) -> pd.DataFrame:
    rows = []
    for name in stock_keys:
        ticker = STOCKS[name]
        hist = load_history(ticker, period)
        if hist.empty:
            continue
        close = hist["Close"]
        current = close.iloc[-1]
        prev = close.iloc[-2] if len(close) > 1 else current
        change = current - prev
        pct = change / prev * 100
        high52 = close.rolling(min(252, len(close))).max().iloc[-1]
        low52 = close.rolling(min(252, len(close))).min().iloc[-1]
        rows.append({
            "종목": name,
            "티커": ticker,
            "현재가": int(current),
            "전일대비": int(change),
            "등락률(%)": round(pct, 2),
            "52주 고가": int(high52),
            "52주 저가": int(low52),
            "거래량": int(hist["Volume"].iloc[-1]),
        })
    return pd.DataFrame(rows)


# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.title("⚙️ 설정")
page = st.sidebar.radio("페이지", ["전체 현황", "종목 분석", "종목 비교"])
period_label = st.sidebar.selectbox("조회 기간", list(PERIOD_MAP.keys()), index=3)
period = PERIOD_MAP[period_label]
st.sidebar.markdown("---")
st.sidebar.caption(f"마지막 갱신: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
st.sidebar.caption("데이터: Yahoo Finance (1시간 캐시)")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1: 전체 현황
# ══════════════════════════════════════════════════════════════════════════════
if page == "전체 현황":
    st.title("📊 국내 대표 주식 전체 현황")

    with st.spinner("20개 종목 데이터를 불러오는 중..."):
        df = load_all_summary(period, tuple(STOCKS.keys()))

    if df.empty:
        st.error("데이터를 불러오지 못했습니다.")
        st.stop()

    # 요약 지표
    up_count = (df["등락률(%)"] > 0).sum()
    down_count = (df["등락률(%)"] < 0).sum()
    avg_chg = df["등락률(%)"].mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("조회 종목 수", f"{len(df)}개")
    c2.metric("상승 종목", f"{up_count}개", delta=f"+{up_count}")
    c3.metric("하락 종목", f"{down_count}개", delta=f"-{down_count}", delta_color="inverse")
    c4.metric("평균 등락률", f"{avg_chg:.2f}%", delta=f"{avg_chg:.2f}%")

    st.markdown("---")

    # 등락률 바 차트
    colors = ["#f38ba8" if v >= 0 else "#89dceb" for v in df["등락률(%)"]]
    fig_bar = go.Figure(go.Bar(
        x=df["종목"],
        y=df["등락률(%)"],
        marker_color=colors,
        text=[f"{v:+.2f}%" for v in df["등락률(%)"]],
        textposition="outside",
    ))
    fig_bar.update_layout(
        title="종목별 등락률",
        yaxis_title="등락률 (%)",
        template="plotly_dark",
        height=350,
        margin=dict(t=40, b=0),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("---")
    st.subheader("📋 종목 현황 테이블")

    def color_change(val):
        color = "#f38ba8" if val > 0 else ("#89dceb" if val < 0 else "white")
        return f"color: {color}"

    styled = (
        df.style
        .map(color_change, subset=["등락률(%)", "전일대비"])
        .format({
            "현재가": "{:,}",
            "전일대비": "{:+,}",
            "등락률(%)": "{:+.2f}%",
            "52주 고가": "{:,}",
            "52주 저가": "{:,}",
            "거래량": "{:,}",
        })
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2: 종목 분석
# ══════════════════════════════════════════════════════════════════════════════
elif page == "종목 분석":
    st.title("🔍 종목 상세 분석")

    stock_name = st.sidebar.selectbox("종목 선택", list(STOCKS.keys()))
    chart_type = st.sidebar.radio("차트 유형", ["캔들스틱", "라인"])
    show_ma = st.sidebar.multiselect("이동평균선", [5, 20, 60, 120], default=[20])

    ticker = STOCKS[stock_name]

    with st.spinner(f"{stock_name} 데이터 로드 중..."):
        hist = load_history(ticker, period)

    if hist.empty:
        st.warning("데이터를 불러올 수 없습니다.")
        st.stop()

    close = hist["Close"]
    current = close.iloc[-1]
    prev = close.iloc[-2] if len(close) > 1 else current
    change = current - prev
    pct = change / prev * 100
    period_high = close.max()
    period_low = close.min()
    avg_vol = hist["Volume"].mean()

    st.subheader(f"{stock_name}  ({ticker})")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("현재가", f"{int(current):,}원", f"{int(change):+,} ({pct:+.2f}%)")
    c2.metric("기간 최고가", f"{int(period_high):,}원")
    c3.metric("기간 최저가", f"{int(period_low):,}원")
    c4.metric("기간 수익률", f"{(current / close.iloc[0] - 1) * 100:.2f}%")
    c5.metric("평균 거래량", f"{int(avg_vol):,}")

    st.markdown("---")

    # 주가 차트
    fig = go.Figure()
    if chart_type == "캔들스틱":
        fig.add_trace(go.Candlestick(
            x=hist.index,
            open=hist["Open"], high=hist["High"],
            low=hist["Low"], close=hist["Close"],
            name="캔들",
            increasing_line_color="#f38ba8",
            decreasing_line_color="#89dceb",
        ))
    else:
        fig.add_trace(go.Scatter(
            x=hist.index, y=close,
            mode="lines", name="종가",
            line=dict(color="#cba6f7", width=2),
        ))

    ma_colors = {5: "#fab387", 20: "#a6e3a1", 60: "#89b4fa", 120: "#f5c2e7"}
    for w in show_ma:
        if len(close) >= w:
            ma = close.rolling(w).mean()
            fig.add_trace(go.Scatter(
                x=hist.index, y=ma,
                mode="lines", name=f"MA{w}",
                line=dict(color=ma_colors.get(w, "#cdd6f4"), width=1.5, dash="dot"),
            ))

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        height=450,
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

    # 거래량 차트
    vol_colors = [
        "#f38ba8" if close.iloc[i] >= (close.iloc[i - 1] if i > 0 else close.iloc[i]) else "#89dceb"
        for i in range(len(hist))
    ]
    fig_vol = go.Figure(go.Bar(
        x=hist.index, y=hist["Volume"],
        marker_color=vol_colors, name="거래량",
    ))
    fig_vol.update_layout(
        title="거래량",
        template="plotly_dark",
        height=200,
        margin=dict(l=0, r=0, t=30, b=0),
    )
    st.plotly_chart(fig_vol, use_container_width=True)

    # 최근 5일 테이블
    st.subheader("📋 최근 거래 데이터")
    recent = hist.tail(10).sort_index(ascending=False).reset_index()
    date_col = "Date" if "Date" in recent.columns else "Datetime"
    recent[date_col] = pd.to_datetime(recent[date_col]).dt.strftime("%Y-%m-%d")
    recent = recent.rename(columns={date_col: "날짜"})
    for col in ["Open", "High", "Low", "Close"]:
        recent[col] = recent[col].apply(lambda x: f"{int(x):,}")
    recent["Volume"] = recent["Volume"].apply(lambda x: f"{int(x):,}")
    st.dataframe(
        recent[["날짜", "Open", "High", "Low", "Close", "Volume"]],
        use_container_width=True, hide_index=True,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3: 종목 비교
# ══════════════════════════════════════════════════════════════════════════════
else:
    st.title("⚖️ 종목 비교")

    selected = st.sidebar.multiselect(
        "비교 종목 선택 (2~5개)",
        list(STOCKS.keys()),
        default=list(STOCKS.keys())[:3],
    )

    if len(selected) < 2:
        st.info("사이드바에서 2개 이상의 종목을 선택하세요.")
        st.stop()

    if len(selected) > 5:
        st.warning("최대 5개까지 비교 가능합니다.")
        selected = selected[:5]

    with st.spinner("비교 데이터 로드 중..."):
        all_hist = {name: load_history(STOCKS[name], period) for name in selected}

    # 정규화 수익률 비교 (첫날 = 100)
    fig_norm = go.Figure()
    palette = px.colors.qualitative.Pastel
    for i, name in enumerate(selected):
        hist = all_hist[name]
        if hist.empty:
            continue
        norm = hist["Close"] / hist["Close"].iloc[0] * 100
        fig_norm.add_trace(go.Scatter(
            x=hist.index, y=norm,
            mode="lines", name=name,
            line=dict(color=palette[i % len(palette)], width=2),
        ))

    fig_norm.add_hline(y=100, line_dash="dot", line_color="gray")
    fig_norm.update_layout(
        title=f"정규화 수익률 비교 (기준: 100, {period_label})",
        yaxis_title="상대 수익률",
        template="plotly_dark",
        hovermode="x unified",
        height=420,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(fig_norm, use_container_width=True)

    st.markdown("---")

    # 등락률 비교 표
    summary_rows = []
    for name in selected:
        hist = all_hist[name]
        if hist.empty:
            continue
        close = hist["Close"]
        total_ret = (close.iloc[-1] / close.iloc[0] - 1) * 100
        vol_avg = hist["Volume"].mean()
        summary_rows.append({
            "종목": name,
            "시작가": int(close.iloc[0]),
            "현재가": int(close.iloc[-1]),
            f"기간 수익률(%)": round(total_ret, 2),
            "기간 최고가": int(close.max()),
            "기간 최저가": int(close.min()),
            "평균 거래량": int(vol_avg),
        })

    df_cmp = pd.DataFrame(summary_rows)

    def color_ret(val):
        return f"color: {'#f38ba8' if val > 0 else '#89dceb'}"

    st.subheader("📋 비교 요약")
    styled_cmp = (
        df_cmp.style
        .map(color_ret, subset=[f"기간 수익률(%)"])
        .format({
            "시작가": "{:,}",
            "현재가": "{:,}",
            f"기간 수익률(%)": "{:+.2f}%",
            "기간 최고가": "{:,}",
            "기간 최저가": "{:,}",
            "평균 거래량": "{:,.0f}",
        })
    )
    st.dataframe(styled_cmp, use_container_width=True, hide_index=True)

    # 거래량 비교 박스플롯
    vol_data = []
    for name in selected:
        hist = all_hist[name]
        if hist.empty:
            continue
        for v in hist["Volume"]:
            vol_data.append({"종목": name, "거래량": v})

    if vol_data:
        fig_box = px.box(
            pd.DataFrame(vol_data),
            x="종목", y="거래량",
            color="종목",
            title="거래량 분포 비교",
            template="plotly_dark",
            color_discrete_sequence=palette,
        )
        fig_box.update_layout(height=350, showlegend=False, margin=dict(t=40, b=0))
        st.plotly_chart(fig_box, use_container_width=True)
