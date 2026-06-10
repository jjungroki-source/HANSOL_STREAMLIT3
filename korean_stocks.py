import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

# 국내 주식 10개 (Yahoo Finance 티커)
STOCKS = {
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "삼성바이오로직스": "207940.KS",
    "현대차": "005380.KS",
    "POSCO홀딩스": "005490.KS",
    "카카오": "035720.KS",
    "NAVER": "035420.KS",
    "기아": "000270.KS",
    "셀트리온": "068270.KS",
}

st.set_page_config(
    page_title="국내 주식 대시보드",
    page_icon="📈",
    layout="wide",
)

st.title("📈 국내 주식 대시보드")
st.caption("Yahoo Finance 기반 국내 주요 주식 10종목 실시간 현황")

# 사이드바 설정
st.sidebar.header("⚙️ 설정")
period_options = {"1개월": "1mo", "3개월": "3mo", "6개월": "6mo", "1년": "1y", "2년": "2y"}
selected_period_label = st.sidebar.selectbox("조회 기간", list(period_options.keys()), index=2)
selected_period = period_options[selected_period_label]

selected_stocks = st.sidebar.multiselect(
    "종목 선택",
    list(STOCKS.keys()),
    default=list(STOCKS.keys()),
)

if not selected_stocks:
    st.warning("사이드바에서 종목을 1개 이상 선택하세요.")
    st.stop()

tickers = {name: STOCKS[name] for name in selected_stocks}


@st.cache_data(ttl=300)
def fetch_stock_data(ticker_dict, period):
    data = {}
    info_data = {}
    for name, ticker in ticker_dict.items():
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period=period)
            if not hist.empty:
                data[name] = hist
            info = t.fast_info
            info_data[name] = {
                "현재가": getattr(info, "last_price", None),
                "전일대비": None,
                "등락률": None,
                "시가총액": getattr(info, "market_cap", None),
                "52주 최고": getattr(info, "year_high", None),
                "52주 최저": getattr(info, "year_low", None),
            }
            if name in data and len(data[name]) >= 2:
                close = data[name]["Close"]
                prev = close.iloc[-2]
                curr = close.iloc[-1]
                info_data[name]["전일대비"] = curr - prev
                info_data[name]["등락률"] = (curr - prev) / prev * 100
        except Exception:
            pass
    return data, info_data


with st.spinner("데이터 수집 중..."):
    stock_data, stock_info = fetch_stock_data(
        {name: STOCKS[name] for name in selected_stocks}, selected_period
    )

if not stock_data:
    st.error("데이터를 불러올 수 없습니다. 잠시 후 다시 시도하세요.")
    st.stop()

# ── 요약 카드 ──────────────────────────────────────────────
st.subheader("📊 종목 현황")
cols = st.columns(min(5, len(selected_stocks)))
for i, name in enumerate(selected_stocks):
    if name not in stock_info:
        continue
    info = stock_info[name]
    price = info["현재가"]
    change = info["등락률"]
    col = cols[i % len(cols)]
    with col:
        delta_str = f"{change:+.2f}%" if change is not None else "N/A"
        price_str = f"₩{price:,.0f}" if price else "N/A"
        color = "🔴" if (change or 0) < 0 else "🟢"
        st.metric(
            label=f"{color} {name}",
            value=price_str,
            delta=delta_str,
        )

st.divider()

# ── 상세 정보 테이블 ────────────────────────────────────────
st.subheader("📋 상세 정보")
rows = []
for name in selected_stocks:
    if name not in stock_info:
        continue
    info = stock_info[name]
    mkt_cap = info["시가총액"]
    rows.append({
        "종목": name,
        "현재가 (원)": f"{info['현재가']:,.0f}" if info["현재가"] else "-",
        "전일대비 (원)": f"{info['전일대비']:+,.0f}" if info["전일대비"] else "-",
        "등락률 (%)": f"{info['등락률']:+.2f}" if info["등락률"] else "-",
        "52주 최고": f"{info['52주 최고']:,.0f}" if info["52주 최고"] else "-",
        "52주 최저": f"{info['52주 최저']:,.0f}" if info["52주 최저"] else "-",
        "시가총액 (억)": f"{mkt_cap / 1e8:,.0f}" if mkt_cap else "-",
    })

if rows:
    df_info = pd.DataFrame(rows).set_index("종목")
    st.dataframe(df_info, use_container_width=True)

st.divider()

# ── 주가 차트 ───────────────────────────────────────────────
st.subheader("📉 주가 추이")

chart_tab1, chart_tab2 = st.tabs(["선 차트", "캔들 차트"])

with chart_tab1:
    fig_line = go.Figure()
    for name, hist in stock_data.items():
        close = hist["Close"]
        # 기준점 대비 수익률(%)로 정규화
        normalized = (close / close.iloc[0] - 1) * 100
        fig_line.add_trace(go.Scatter(
            x=normalized.index,
            y=normalized.values,
            name=name,
            mode="lines",
        ))
    fig_line.update_layout(
        title=f"수익률 비교 (기준: {selected_period_label} 전 = 0%)",
        xaxis_title="날짜",
        yaxis_title="수익률 (%)",
        hovermode="x unified",
        height=500,
    )
    st.plotly_chart(fig_line, use_container_width=True)

with chart_tab2:
    candle_stock = st.selectbox("종목 선택", list(stock_data.keys()), key="candle")
    hist = stock_data[candle_stock]
    fig_candle = go.Figure(go.Candlestick(
        x=hist.index,
        open=hist["Open"],
        high=hist["High"],
        low=hist["Low"],
        close=hist["Close"],
        name=candle_stock,
    ))
    fig_candle.update_layout(
        title=f"{candle_stock} 캔들 차트",
        xaxis_title="날짜",
        yaxis_title="가격 (원)",
        xaxis_rangeslider_visible=False,
        height=500,
    )
    st.plotly_chart(fig_candle, use_container_width=True)

st.divider()

# ── 거래량 차트 ─────────────────────────────────────────────
st.subheader("📦 거래량 추이")
vol_stock = st.selectbox("종목 선택", list(stock_data.keys()), key="volume")
hist_vol = stock_data[vol_stock]
fig_vol = px.bar(
    x=hist_vol.index,
    y=hist_vol["Volume"],
    title=f"{vol_stock} 거래량",
    labels={"x": "날짜", "y": "거래량"},
    color=hist_vol["Close"].diff().apply(lambda x: "상승" if x >= 0 else "하락"),
    color_discrete_map={"상승": "#EF553B", "하락": "#636EFA"},
)
fig_vol.update_layout(height=350, showlegend=True)
st.plotly_chart(fig_vol, use_container_width=True)

st.divider()

# ── 원시 데이터 ─────────────────────────────────────────────
with st.expander("🗂️ 원시 데이터 보기"):
    raw_stock = st.selectbox("종목 선택", list(stock_data.keys()), key="raw")
    df_raw = stock_data[raw_stock].copy()
    df_raw.index = df_raw.index.strftime("%Y-%m-%d")
    df_raw.columns = [c.split(" ")[0] for c in df_raw.columns]
    st.dataframe(df_raw.tail(30).iloc[::-1], use_container_width=True)
    csv = df_raw.to_csv(encoding="utf-8-sig")
    st.download_button(
        "📥 CSV 다운로드",
        data=csv,
        file_name=f"{raw_stock}_주가데이터.csv",
        mime="text/csv",
    )

st.caption(f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 데이터 출처: Yahoo Finance")
