import time
from datetime import datetime

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel

app = FastAPI(title="Node 2: Stream Processor")

# --- CẤU TRÚC DỮ LIỆU BỘ ĐỆM RAM (In-Memory State Maps) ---
# Mô phỏng cấu trúc Symmetric Hash Join theo giáo trình Özsu
impression_buffer_map = {}  # Key: ImpressionID -> Value: dict dữ liệu
click_buffer_map = {}  # Key: ImpressionID -> Value: dict dữ liệu

# --- CÁC BIẾN ĐO LƯỜNG THƯỚC ĐO THÀNH CÔNG (Metrics) ---
metrics = {
    "total_impressions_received": 0,
    "total_clicks_received": 0,
    "successful_matches_within_10s": 0,
    "late_clicks_over_10s": 0,
    "total_processing_latency_ms": 0,
}


# Định nghĩa cấu trúc dữ liệu đầu vào nhận từ mạng (DTOs)
class ImpressionPayload(BaseModel):
    ImpressionID: str
    UserID: str
    AdID: str
    Timestamp: str


class ClickPayload(BaseModel):
    ClickID: str
    ImpressionID: str
    Timestamp: str


# Hàm ngầm định kỳ quét dọn RAM (Mô phỏng Eviction Policy 1 giờ)
def evict_expired_buffer():
    # Hiện tại chỉ test ghi log
    print(
        f"[Eviction Log] Số lượng bản ghi hiện tại trong RAM: Impression={len(impression_buffer_map)}, Click={len(click_buffer_map)}"
    )


@app.post("/impression")
async def receive_impression(
    payload: ImpressionPayload, background_tasks: BackgroundTasks
):
    t_entry = time.time()  # Đo thời gian bắt đầu xử lý bản ghi
    metrics["total_impressions_received"] += 1

    imp_id = payload.ImpressionID

    # 1. INSERT: Đưa lượt xem quảng cáo vào bộ đệm RAM
    impression_buffer_map[imp_id] = {
        "UserID": payload.UserID,
        "AdID": payload.AdID,
        "Timestamp": payload.Timestamp,
    }

    # 2. PROBE: Kiểm tra chéo xem có lượt click nào đến trước đang đợi không (Out-of-order data)
    joined_result = None
    if imp_id in click_buffer_map:
        joined_result = "Matched thành công (Click đến trước View)"

    # Tính Latency xử lý của Node
    t_exit = time.time()
    metrics["total_processing_latency_ms"] += (t_exit - t_entry) * 1000

    background_tasks.add_task(evict_expired_buffer)
    return {"status": "Processed Impression", "joined": joined_result}


@app.post("/click")
async def receive_click(payload: ClickPayload, background_tasks: BackgroundTasks):
    t_entry = time.time()
    metrics["total_clicks_received"] += 1

    imp_id = payload.ImpressionID

    # 1. INSERT: Đưa lượt click vào bộ đệm RAM
    click_buffer_map[imp_id] = {
        "ClickID": payload.ClickID,
        "Timestamp": payload.Timestamp,
    }

    # 2. PROBE: Tra cứu ngược trong Impression_Buffer_Map xem có lượt xem tương ứng không
    status = "Unjoined (Đang đợi View hoặc mồ côi)"
    if imp_id in impression_buffer_map:
        # Thực hiện phép toán logic Event-Time Join
        t_imp = datetime.strptime(
            impression_buffer_map[imp_id]["Timestamp"], "%Y-%m-%d %H:%M:%S"
        )
        t_clk = datetime.strptime(payload.Timestamp, "%Y-%m-%d %H:%M:%S")

        # Tính khoảng chênh lệch thời gian sự kiện (Event-Time Delta)
        delta_seconds = (t_clk - t_imp).total_seconds()

        if 0 <= delta_seconds <= 10:
            metrics["successful_matches_within_10s"] += 1
            status = f"Matched hợp lệ (Khớp trong {delta_seconds} giây)"
        else:
            metrics["late_clicks_over_10s"] += 1
            status = f"Matched THẤT BẠI (Quá cửa sổ 10s: trễ {delta_seconds} giây)"

    t_exit = time.time()
    metrics["total_processing_latency_ms"] += (t_exit - t_entry) * 1000

    background_tasks.add_task(evict_expired_buffer)
    return {"status": status}


# Endpoint để Node 3 (Giao diện Streamlit) gọi sang lấy số liệu thống kê thời gian thực
@app.get("/get_metrics")
async def get_system_metrics():
    # Tính toán Match Rate dựa trên công thức yêu cầu trong đề bài
    total_clicks = metrics["total_clicks_received"]
    match_rate = (
        (metrics["successful_matches_within_10s"] / total_clicks * 100)
        if total_clicks > 0
        else 0.0
    )

    avg_latency = (
        (
            metrics["total_processing_latency_ms"]
            / (metrics["total_impressions_received"] + total_clicks)
        )
        if (metrics["total_impressions_received"] + total_clicks) > 0
        else 0.0
    )

    return {
        "match_rate_percentage": round(match_rate, 2),
        "avg_processing_latency_ms": round(avg_latency, 4),
        "buffer_ram_usage_records": len(impression_buffer_map) + len(click_buffer_map),
        "successful_matches": metrics["successful_matches_within_10s"],
        "late_clicks": metrics["late_clicks_over_10s"],
        "total_clicks": total_clicks,
    }


if __name__ == "__main__":
    import uvicorn

    # Chạy trạm xử lý chính trên cổng 5002
    uvicorn.run(app, host="127.0.0.1", port=5002)
