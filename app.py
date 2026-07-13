from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

from config import DEFAULT_ACTUAL_FILE, DEFAULT_FORECAST_FILE
from parser import build_dataset

st.set_page_config(page_title="電力料金分析ダッシュボード", page_icon="⚡", layout="wide")
st.title("⚡ 電力料金分析ダッシュボード")
st.caption("実績・見込みのExcelを自動統合し、月次の電力料金を可視化します。")

with st.sidebar:
    st.header("データ読込")
    actual = st.text_input("実績ファイル", str(DEFAULT_ACTUAL_FILE))
    forecast = st.text_input("見込みファイル", str(DEFAULT_FORECAST_FILE))
    if st.button("再読み込み", type="primary"):
        st.cache_data.clear()

@st.cache_data(show_spinner="Excelを解析しています…")
def load_data(actual_path: str, forecast_path: str) -> pd.DataFrame:
    return build_dataset(actual_path, forecast_path)

data = load_data(actual, forecast)
if data.empty:
    st.error("データを読み込めませんでした。左のファイルパスを確認してください。")
    st.stop()

with st.sidebar:
    years = st.multiselect("年度", sorted(data["年度"].dropna().unique()), default=sorted(data["年度"].dropna().unique()))
    kinds = st.multiselect("データ種別", data["データ種別"].unique(), default=list(data["データ種別"].unique()))

filtered = data[data["年度"].isin(years) & data["データ種別"].isin(kinds)].copy()
if filtered.empty:
    st.warning("選択条件に該当するデータがありません。")
    st.stop()

latest = filtered.sort_values("年月").iloc[-1]
total_fee, total_usage = filtered["料金"].sum(), filtered["使用量"].sum()
average_unit = total_fee / total_usage if total_usage else 0
cards = st.columns(4)
cards[0].metric("総電力料金", f"¥{total_fee:,.0f}")
cards[1].metric("総使用量", f"{total_usage:,.0f} kWh")
cards[2].metric("平均単価", f"¥{average_unit:,.2f}/kWh")
cards[3].metric("最新月", latest["年月表示"], f"¥{latest['料金']:,.0f}")

tab_trend, tab_compare, tab_detail = st.tabs(["推移・KPI", "年度比較", "明細・出力"])
with tab_trend:
    metric = st.selectbox("推移を見る指標", ["料金", "使用量", "単価"], format_func=lambda x: {"料金":"料金（円）", "使用量":"使用量（kWh）", "単価":"単価（円/kWh）"}[x])
    figure = px.line(filtered, x="年月表示", y=metric, color="データ種別", markers=True, title=f"{metric}の月次推移")
    figure.update_layout(xaxis_title="年月", yaxis_title=metric, legend_title="種別")
    st.plotly_chart(figure, use_container_width=True)
    kpis = st.columns(3)
    kpis[0].metric("最高料金", f"¥{filtered['料金'].max():,.0f}")
    kpis[1].metric("最低料金", f"¥{filtered['料金'].min():,.0f}")
    kpis[2].metric("平均料金", f"¥{filtered['料金'].mean():,.0f}")
    st.subheader("異常値候補")
    check = filtered.copy()
    check["使用量変化率"] = check.groupby("データ種別")["使用量"].pct_change()
    alerts = check[check["使用量変化率"].abs() >= 0.2][["年月表示", "データ種別", "使用量", "使用量変化率"]]
    st.dataframe(alerts, use_container_width=True, hide_index=True)

with tab_compare:
    available_years = sorted(filtered["年"].unique())
    selected_years = st.multiselect("比較する年（最大2年）", available_years, default=available_years[-2:], max_selections=2)
    comparison = filtered[filtered["年"].isin(selected_years)].copy()
    comparison["月表示"] = comparison["月"].astype(str) + "月"
    st.plotly_chart(px.bar(comparison, x="月表示", y="料金", color="年", barmode="group", title="年別・月別料金比較"), use_container_width=True)
    st.dataframe(comparison.pivot_table(index="月表示", columns="年", values=["料金", "使用量", "単価"], aggfunc="sum"), use_container_width=True)

with tab_detail:
    display = filtered.drop(columns=["年月"], errors="ignore")
    st.dataframe(display, use_container_width=True, hide_index=True)
    csv = display.to_csv(index=False).encode("utf-8-sig")
    st.download_button("CSVを書き出す", csv, "電力データ.csv", "text/csv")
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        display.to_excel(writer, sheet_name="電力集計", index=False)
    st.download_button("Excelを書き出す", output.getvalue(), "電力集計.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
