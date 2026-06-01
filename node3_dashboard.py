import streamlit as st
import requests
import time
import pandas as pd

# Cấu hình giao diện Dashboard
st.set_page_config(
    page_title="Real-Time Ad Attribution Dashboard", page_icon="📊", layout="wide"
)

st.title("📊 Real-Time Distributed Ad-Click Attribution Dashboard")
st.markdown("### **Topic 113: Stream-to-Stream Sliding Window Join System**")
st.write(
    "Hệ thống phân tán giám sát hiệu năng xử lý luồng dữ liệu thời gian thực giữa các Nodes."
)

# Khởi tạo lưu trữ lịch sử trong Session State để vẽ biểu đồ đường (Trend lines)
if "history_match_rate" not in st.session_state:
    st.session_state.history_match_rate = []
if "history_latency" not in st.session_state:
    st.session_state.history_latency = []
if "history_ram" not in st.session_state:
    st.session_state.history_ram = []
if "time_ticks" not in st.session_state:
    st.session_state.time_ticks = []

# Tạo một vùng trống (Placeholder) để Streamlit liên tục cập nhật dữ liệu mà không bị tải lại toàn bộ trang
placeholder = st.empty()

# Vòng lặp vô hạn để cập nhật dữ liệu Real-time (Mỗi 1 giây quét 1 lần)
tick = 0
while True:
    try:
        # Gọi API sang Node 2 để lấy số liệu thống kê hiện tại
        response = requests.get("http://127.0.0.1:5002/get_metrics", timeout=1)
        data = response.json()
    except Exception as e:
        # Trường hợp Node 2 chưa bật hoặc bị sập (Kịch bản Failure Test sau này)
        data = {
            "match_rate_percentage": 0.0,
            "avg_processing_latency_ms": 0.0,
            "buffer_ram_usage_records": 0,
            "successful_matches": 0,
            "late_clicks": 0,
            "total_clicks": 0,
        }

    # Cập nhật mảng lịch sử (Giới hạn tối đa 30 điểm dữ liệu gần nhất để biểu đồ không bị dày quá)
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

    # Đổ dữ liệu vào vùng giao diện trống đã tạo
    with placeholder.container():

        # --- PHẦN 1: THẺ SỐ LIỆU ĐỊNG LƯỢNG (Key Metrics) ---
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(
                label="🎯 Match Rate (Cửa sổ 10s)",
                value=f"{data['match_rate_percentage']}%",
            )
        with col2:
            st.metric(
                label="⚡ Latency xử lý trung bình",
                value=f"{data['avg_processing_latency_ms']} ms",
            )
        with col3:
            st.metric(
                label="💾 Khối lượng Bộ đệm RAM",
                value=f"{data['buffer_ram_usage_records']} bản ghi",
            )
        with col4:
            st.metric(label="🖱️ Tổng lượt Clicks nhận được", value=data["total_clicks"])

        st.markdown("---")

        # --- PHẦN 2: BIỂU ĐỒ TRỰC QUAN HÓA THỜI GIAN THỰC (Real-Time Charts) ---
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("📈 Xu hướng Tỷ lệ khớp quảng cáo (Match Rate %)")
            df_match = pd.DataFrame(
                {
                    "Thời gian": st.session_state.time_ticks,
                    "Match Rate (%)": st.session_state.history_match_rate,
                }
            )
            st.line_chart(df_match.set_index("Thời gian"), color="#FF4B4B")

            st.subheader("📊 Phân tích kết quả Khớp dữ liệu (Attribution Breakdown)")
            chart_data = pd.DataFrame(
                {
                    "Trạng thái": [
                        "Thành công (Khớp đúng giờ)",
                        "Thất bại (Click bị trễ)",
                    ],
                    "Số lượng": [data["successful_matches"], data["late_clicks"]],
                }
            )
            st.bar_chart(chart_data.set_index("Trạng thái"), color="#29B5E8")

        with col_right:
            st.subheader("📉 Biến động Độ trễ mạng & Xử lý (Processing Latency)")
            df_latency = pd.DataFrame(
                {
                    "Thời gian": st.session_state.time_ticks,
                    "Latency (ms)": st.session_state.history_latency,
                }
            )
            st.line_chart(df_latency.set_index("Thời gian"), color="#00F0FF")

            st.subheader("📦 Dung lượng Bộ đệm RAM tích lũy theo thời gian")
            df_ram = pd.DataFrame(
                {
                    "Thời gian": st.session_state.time_ticks,
                    "RAM Records": st.session_state.history_ram,
                }
            )
            st.line_chart(df_ram.set_index("Thời gian"), color="#FFAA00")

        # Thể hiện trạng thái kết nối với Node 2
        if data["total_clicks"] == 0 and data["buffer_ram_usage_records"] == 0:
            st.warning(
                "⚠️ Đang đợi dữ liệu luồng từ Node 1 đẩy vào Node 2... Hoặc Node 2 đang ngoại tuyến."
            )
        else:
            st.success(
                "🟢 Hệ thống Phân tán đang kết nối và xử lý luồng dữ liệu ổn định!"
            )

    # Nghỉ 1 giây trước khi quét vòng lặp kế tiếp
    time.sleep(1)
