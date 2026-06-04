import streamlit as st
import requests
import time
import pandas as pd
import os

NODE2_URL = os.getenv("NODE2_URL", "http://127.0.0.1:5002")

st.set_page_config(page_title="Real-Time Ad Attribution", page_icon="📊", layout="wide")
st.title("📊 Real-Time Distributed Ad-Click Attribution")
st.markdown("Hệ thống xử lý **Symmetric Hash Join** & Quản lý cửa sổ thời gian (Event-Time Window)")

if "history_match_rate" not in st.session_state:
    st.session_state.history_match_rate = []
if "history_latency" not in st.session_state:
    st.session_state.history_latency = []
if "history_ram_records" not in st.session_state:
    st.session_state.history_ram_records = []
if "time_ticks" not in st.session_state:
    st.session_state.time_ticks = []

placeholder = st.empty()
tick = 0

while True:
    try:
        response = requests.get(f"{NODE2_URL}/get_metrics", timeout=1)
        data = response.json()
    except Exception as e:
        data = {
            "match_rate_percentage": 0.0, "avg_processing_latency_ms": 0.0,
            "buffer_ram_usage_records": 0, "current_ram_bytes": 0, "estimated_ram_1h_mb": 0.0,
            "successful_matches": 0, "late_clicks": 0, "missed_clicks": 0, 
            "total_clicks": 0, "total_impressions": 0
        }

    tick += 1
    st.session_state.time_ticks.append(tick)
    st.session_state.history_match_rate.append(data["match_rate_percentage"])
    st.session_state.history_latency.append(data["avg_processing_latency_ms"])
    st.session_state.history_ram_records.append(data["buffer_ram_usage_records"])
    
    if len(st.session_state.time_ticks) > 30:
        st.session_state.time_ticks.pop(0)
        st.session_state.history_match_rate.pop(0)
        st.session_state.history_latency.pop(0)
        st.session_state.history_ram_records.pop(0)

    with placeholder.container():
        # --- HÀNG 1: CHỈ SỐ LƯU LƯỢNG ---
        st.markdown("### 1. Phân tích Lưu lượng (Traffic & Latency)")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric(label="🎯 Match Rate", value=f"{data['match_rate_percentage']}%")
        col2.metric(label="⚡ Latency Xử lý", value=f"{data['avg_processing_latency_ms']} ms")
        col3.metric(label="👁️ Tổng Impressions", value=data['total_impressions'])
        col4.metric(label="🖱️ Tổng Clicks", value=data['total_clicks'])
        
        # --- HÀNG 2: COST MODEL (TÍNH TOÁN RAM 1 GIỜ) ---
        st.markdown("### 2. Mô hình Chi phí Lưu trữ (Distributed Cost Model)")
        c1, c2, c3 = st.columns(3)
        c1.info(f"💾 **RAM đang dùng:** {data['current_ram_bytes']} Bytes \n\n *(Cho {data['buffer_ram_usage_records']} bản ghi hiện tại)*")
        c2.warning(f"🔮 **Dự phóng RAM 1 Giờ:** ~ {data['estimated_ram_1h_mb']} MB \n\n *(Dựa trên Arrival Rate thực tế)*")
        c3.error(f"🗑️ **Missed Clicks (Quá hạn bị xóa):** {data['missed_clicks']} \n\n *(Do không tìm thấy View trong cửa sổ)*")

        st.markdown("---")
        
        # --- HÀNG 3: BIỂU ĐỒ ---
        col_left, col_right = st.columns(2)
        
        with col_left:
            st.subheader("📈 Xu hướng Match Rate (%)")
            df_match = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "Match Rate (%)": st.session_state.history_match_rate})
            st.line_chart(df_match.set_index("Thời gian"), color="#FF4B4B")
            
            st.subheader("📊 Kết quả Khớp dữ liệu (Attribution)")
            chart_data = pd.DataFrame({
                "Trạng thái": ["Match Thành công", "Late Click (Trễ >10s)", "Missed (Mồ côi/Bị xóa)"],
                "Số lượng": [data["successful_matches"], data["late_clicks"], data["missed_clicks"]]
            })
            st.bar_chart(chart_data.set_index("Trạng thái"), color="#29B5E8")

        with col_right:
            st.subheader("📉 Biến động Độ trễ xử lý (Latency - ms)")
            df_latency = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "Latency (ms)": st.session_state.history_latency})
            st.line_chart(df_latency.set_index("Thời gian"), color="#00F0FF")

            st.subheader("📦 Dung lượng Bộ đệm RAM (Số Bản ghi)")
            df_ram = pd.DataFrame({"Thời gian": st.session_state.time_ticks, "RAM Records": st.session_state.history_ram_records})
            st.line_chart(df_ram.set_index("Thời gian"), color="#FFAA00")
            
    time.sleep(1)