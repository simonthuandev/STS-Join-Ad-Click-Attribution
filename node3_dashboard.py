import streamlit as st
import requests
import time
import pandas as pd

st.set_page_config(page_title="Real-Time Ad Attribution", page_icon="📊", layout="wide")
st.title("📊 Real-Time Distributed Ad-Click Attribution Dashboard")

if "history_match_rate" not in st.session_state:
    st.session_state.history_match_rate = []
if "history_latency" not in st.session_state:
    st.session_state.history_latency = []
if "history_ram" not in st.session_state:
    st.session_state.history_ram = []
if "time_ticks" not in st.session_state:
    st.session_state.time_ticks = []

placeholder = st.empty()
tick = 0

while True:
    try:
        response = requests.get("http://127.0.0.1:5002/get_metrics", timeout=1)
        data = response.json()
    except Exception as e:
        data = {
            "match_rate_percentage": 0.0, "avg_processing_latency_ms": 0.0,
            "buffer_ram_usage_records": 0, "successful_matches": 0,
            "late_clicks": 0, "total_clicks": 0, "total_impressions": 0
        }

    tick += 1
    st.session_state.time_ticks.append(tick)
    st.session_state.history_match_rate.append(data["match_rate_percentage"])
    st.session_state.history_latency.append(data["avg_processing_latency_ms"])
    st.session_state.history_ram.append(data["buffer_ram_usage_records"])
    
    if len(st.session_state.time_ticks) > 30:
        st.session_state.time_ticks.pop(0)
        st.session_state.history_match_rate.pop(0)
        st.session_state.history_latency.pop(0)
        st.session_state.history_ram.pop(0)

    with placeholder.container():
        # Cập nhật thành 5 Cột để hiển thị cả Impressions
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric(label="🎯 Match Rate", value=f"{data['match_rate_percentage']}%")
        with col2:
            st.metric(label="⚡ Latency", value=f"{data['avg_processing_latency_ms']} ms")
        with col3:
            st.metric(label="💾 Lượng RAM Buffer", value=f"{data['buffer_ram_usage_records']}")
        with col4:
            st.metric(label="🖱️ Clicks", value=data['total_clicks'])
        with col5:
            st.metric(label="👁️ Impressions", value=data['total_impressions']) # HIỂN THỊ TOTAL IMP

        st.markdown("---")
        col_left, col_right = st.columns(2)
        
        with col_left:
            st.subheader("📈 Xu hướng Match Rate (%)")
            df_match = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "Match Rate (%)": st.session_state.history_match_rate})
            st.line_chart(df_match.set_index("Thời gian"), color="#FF4B4B")
            
            st.subheader("📊 Kết quả Khớp dữ liệu")
            chart_data = pd.DataFrame({
                "Trạng thái": ["Thành công", "Thất bại (Trễ)"],
                "Số lượng": [data["successful_matches"], data["late_clicks"]]
            })
            st.bar_chart(chart_data.set_index("Trạng thái"), color="#29B5E8")

        with col_right:
            st.subheader("📉 Biến động Processing Latency")
            df_latency = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "Latency (ms)": st.session_state.history_latency})
            st.line_chart(df_latency.set_index("Thời gian"), color="#00F0FF")

            st.subheader("📦 Dung lượng Bộ đệm RAM")
            df_ram = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "RAM Records": st.session_state.history_ram})
            st.line_chart(df_ram.set_index("Thời gian"), color="#FFAA00")
            
    time.sleep(1)