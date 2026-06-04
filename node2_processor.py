import sys
import time
import json
import os
import asyncio
import heapq
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel

# --- DATA STRUCTURES ---
impression_buffer_map = {}
click_buffer_map = {}
impression_time_heap = []
click_time_heap = []

CHECKPOINT_FILE = "state_checkpoint.json"
processed_records_counter = 0
latest_stream_time = None
first_stream_time = None
system_start_time = time.time()

RETENTION_WINDOW_LENGTH = 3600

metrics = {
    "total_impressions_received": 0,
    "total_clicks_received": 0,
    "successful_matches_within_10s": 0,
    "late_clicks_over_10s": 0,
    "evicted_impressions_unmatched": 0,
    "total_processing_latency_ms": 0,
}

class ImpressionPayload(BaseModel):
    ImpressionID: str
    UserID: str
    AdID: str
    Timestamp: str

class ClickPayload(BaseModel):
    ClickID: str
    ImpressionID: str
    Timestamp: str

def get_exact_record_size():
    """Tính chính xác kích thước byte của 1 bản ghi Unjoined trong Python RAM"""
    sample_record = {"Timestamp": "2026-05-29 12:00:00"}
    exact_size = sys.getsizeof(sample_record) + sys.getsizeof("Timestamp") + sys.getsizeof("2026-05-29 12:00:00")
    return exact_size

def calculate_buffer_memory():
    record_size_bytes = get_exact_record_size()

    current_records = len(impression_buffer_map) + len(click_buffer_map)
    base_dict_size = sys.getsizeof(impression_buffer_map) + sys.getsizeof(click_buffer_map)
    current_ram_bytes = base_dict_size + (current_records * record_size_bytes)

    event_uptime_seconds = 1
    if first_stream_time and latest_stream_time:
        event_uptime_seconds = (latest_stream_time - first_stream_time).total_seconds()
        if event_uptime_seconds <= 0:
            event_uptime_seconds = 1

    total_impressions = metrics["total_impressions_received"]
    impression_arrival_rate = total_impressions / event_uptime_seconds

    # Unjoined ratio: tỉ lệ impression chưa bị eager deletion (chưa match với bất kỳ click nào)
    # joined = match hợp lệ <10s + late click >10s (cả 2 đều đã bị eager deletion xóa khỏi RAM)
    joined_impressions = metrics["successful_matches_within_10s"] + metrics["late_clicks_over_10s"]
    unjoined_ratio = 1.0
    if total_impressions > 0:
        unjoined_ratio = (total_impressions - joined_impressions) / total_impressions

    # Cost Model (Mục 4.4.2): size(R) = card(R) * length(R)
    # card(R) = arrival_rate * window_length * unjoined_ratio
    # length(R) = record_size_bytes
    estimated_unjoined_impressions_1h = impression_arrival_rate * 3600 * unjoined_ratio
    estimated_ram_1h_bytes = estimated_unjoined_impressions_1h * record_size_bytes
    estimated_ram_1h_mb = estimated_ram_1h_bytes / (1024 * 1024)

    return current_ram_bytes, round(estimated_ram_1h_mb, 4)


def evict_expired_buffer_optimized():
    """
    Xóa các bản ghi hết hạn khỏi buffer dựa trên Event-Time.
    """
    if not latest_stream_time:
        return

    evicted_count = 0

    # --- Evict impression buffer ---
    while impression_time_heap:
        t_event, imp_id = impression_time_heap[0]

        if imp_id not in impression_buffer_map:
            heapq.heappop(impression_time_heap)
            continue

        if (latest_stream_time - t_event).total_seconds() > RETENTION_WINDOW_LENGTH:
            heapq.heappop(impression_time_heap)
            del impression_buffer_map[imp_id]
            evicted_count += 1
            metrics["evicted_impressions_unmatched"] += 1
        else:
            break  # Min-heap: gặp cái chưa hết hạn thì toàn bộ phần còn lại cũng chưa

    # --- Evict click mồ côi ---
    while click_time_heap:
        t_event, imp_id = click_time_heap[0]

        # Lazy deletion
        if imp_id not in click_buffer_map:
            heapq.heappop(click_time_heap)
            continue

        if (latest_stream_time - t_event).total_seconds() > RETENTION_WINDOW_LENGTH:
            heapq.heappop(click_time_heap)
            del click_buffer_map[imp_id]
            evicted_count += 1
        else:
            break

    if evicted_count > 0:
        print(f"[Efficient Eviction] Đã dọn dẹp {evicted_count} records quá hạn khỏi buffer")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global impression_buffer_map, click_buffer_map, impression_time_heap, click_time_heap, metrics
    global first_stream_time, latest_stream_time

    recovery_enabled = os.getenv("ENABLE_CHECKPOINT_RECOVERY", "true").lower() == "true"

    if recovery_enabled and os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                checkpoint_data = json.load(f)
                impression_buffer_map = checkpoint_data.get("impression_buffer", {})
                click_buffer_map = checkpoint_data.get("click_buffer", {})
                if "metrics" in checkpoint_data:
                    metrics.update(checkpoint_data["metrics"])

                fst_str = checkpoint_data.get("first_stream_time")
                if fst_str:
                    first_stream_time = datetime.strptime(fst_str, "%Y-%m-%d %H:%M:%S")

                lst_str = checkpoint_data.get("latest_stream_time")
                if lst_str:
                    latest_stream_time = datetime.strptime(lst_str, "%Y-%m-%d %H:%M:%S")

                for imp_id, data in impression_buffer_map.items():
                    t_ev = datetime.strptime(data["Timestamp"], "%Y-%m-%d %H:%M:%S")
                    heapq.heappush(impression_time_heap, (t_ev, imp_id))
                for imp_id, data in click_buffer_map.items():
                    t_ev = datetime.strptime(data["Timestamp"], "%Y-%m-%d %H:%M:%S")
                    heapq.heappush(click_time_heap, (t_ev, imp_id))
                print(f"[Fault-Tolerance] Phục hồi thành công từ Checkpoint!")
        except Exception as e:
            print(f"Lỗi đọc checkpoint: {e}")
    else:
        print("[System] Khởi động hệ thống SẠCH (Fresh Start) - Không khôi phục Checkpoint.")
        if not recovery_enabled and os.path.exists(CHECKPOINT_FILE):
            try:
                os.remove(CHECKPOINT_FILE)
            except:
                pass

    eviction_task = asyncio.create_task(periodic_eviction_worker())
    yield
    eviction_task.cancel()
    save_checkpoint()
    print("[System] Đã lưu Checkpoint trước khi tắt máy!")


app = FastAPI(title="Node 2: Enterprise Stream Processor", lifespan=lifespan)

def save_checkpoint():
    try:
        checkpoint_data = {
            "impression_buffer": impression_buffer_map,
            "click_buffer": click_buffer_map,
            "metrics": metrics,
            "first_stream_time": first_stream_time.strftime("%Y-%m-%d %H:%M:%S") if first_stream_time else None,
            "latest_stream_time": latest_stream_time.strftime("%Y-%m-%d %H:%M:%S") if latest_stream_time else None
        }
        with open(CHECKPOINT_FILE, "w") as f:
            json.dump(checkpoint_data, f, indent=4)
    except Exception as e:
        print(f"Lỗi ghi checkpoint: {e}")

async def periodic_eviction_worker():
    """Background worker: chạy eviction định kỳ như một lớp bảo vệ thứ hai.
    Lớp chính là eviction đồng bộ trong mỗi endpoint."""
    while True:
        try:
            evict_expired_buffer_optimized()
        except Exception as e:
            pass
        await asyncio.sleep(3)


@app.post("/impression")
async def receive_impression(payload: ImpressionPayload):
    global processed_records_counter, latest_stream_time, first_stream_time
    t_entry = time.time()
    metrics["total_impressions_received"] += 1
    processed_records_counter += 1

    t_curr = datetime.strptime(payload.Timestamp, "%Y-%m-%d %H:%M:%S")
    if not first_stream_time or t_curr < first_stream_time:
        first_stream_time = t_curr
    if not latest_stream_time or t_curr > latest_stream_time:
        latest_stream_time = t_curr

    # Đảm bảo: nếu click trong click_buffer đã hết 3600s tính theo event-time,
    # nó sẽ bị xóa trước khi ta probe — tránh match nhầm với click đã hết hạn.
    evict_expired_buffer_optimized()

    imp_id = payload.ImpressionID
    status = "Inserted View"
    log_color = "👁️ [VIEW IN]"

    if imp_id in click_buffer_map:
        t_clk = datetime.strptime(click_buffer_map[imp_id]["Timestamp"], "%Y-%m-%d %H:%M:%S")
        delta_seconds = (t_clk - t_curr).total_seconds()
        del click_buffer_map[imp_id]

        if 0 <= delta_seconds <= 10:
            metrics["successful_matches_within_10s"] += 1
            status = "MATCH (OUT-OF-ORDER): View đến trễ nhưng tìm thấy Click!"
            log_color = "🚀 [OUT-OF-ORDER MATCH]"
        else:
            metrics["late_clicks_over_10s"] += 1
            status = f"MATCH FAIL: Out-of-order nhưng quá 10s ({delta_seconds}s)"
            log_color = "❌ [LATE MATCH]"
    else:
        impression_buffer_map[imp_id] = {"Timestamp": payload.Timestamp}
        heapq.heappush(impression_time_heap, (t_curr, imp_id))

    if processed_records_counter % 20 == 0:
        save_checkpoint()

    metrics["total_processing_latency_ms"] += (time.time() - t_entry) * 1000
    print(f"{log_color} ID: {imp_id} | {status}")
    return {"status": status}


@app.post("/click")
async def receive_click(payload: ClickPayload):
    global processed_records_counter, latest_stream_time, first_stream_time
    t_entry = time.time()
    metrics["total_clicks_received"] += 1
    processed_records_counter += 1

    t_curr = datetime.strptime(payload.Timestamp, "%Y-%m-%d %H:%M:%S")
    if not first_stream_time or t_curr < first_stream_time:
        first_stream_time = t_curr
    if not latest_stream_time or t_curr > latest_stream_time:
        latest_stream_time = t_curr

    # Gọi eviction đồng bộ ngay bây giờ: impression nào hết 3600s (event-time)
    # sẽ bị xóa TRƯỚC khi probe, thay vì phụ thuộc vào background worker.
    evict_expired_buffer_optimized()

    imp_id = payload.ImpressionID
    status = "WAIT: Click đến sớm, chờ View!"
    log_color = "⏳ [EARLY CLICK]"

    if imp_id in impression_buffer_map:
        t_imp = datetime.strptime(impression_buffer_map[imp_id]["Timestamp"], "%Y-%m-%d %H:%M:%S")
        delta_seconds = (t_curr - t_imp).total_seconds()
        del impression_buffer_map[imp_id]

        if 0 <= delta_seconds <= 10:
            metrics["successful_matches_within_10s"] += 1
            status = f"MATCH CHUẨN: Khớp View thành công sau {delta_seconds}s"
            log_color = "✅ [MATCHED]"
        else:
            metrics["late_clicks_over_10s"] += 1
            status = f"LATE CLICK: Click đến quá trễ ({delta_seconds}s)"
            log_color = "❌ [LATE CLICK]"
    else:
        click_buffer_map[imp_id] = {"Timestamp": payload.Timestamp}
        heapq.heappush(click_time_heap, (t_curr, imp_id))

    if processed_records_counter % 20 == 0:
        save_checkpoint()

    metrics["total_processing_latency_ms"] += (time.time() - t_entry) * 1000
    print(f"{log_color} IMP_ID: {imp_id} | {status}")
    return {"status": status}


@app.get("/get_metrics")
async def get_system_metrics():
    total_clicks = metrics["total_clicks_received"]
    match_rate = (metrics["successful_matches_within_10s"] / total_clicks * 100) if total_clicks > 0 else 0.0
    total_events = metrics["total_impressions_received"] + total_clicks
    avg_latency = (metrics["total_processing_latency_ms"] / total_events) if total_events > 0 else 0.0

    current_ram_bytes, estimated_ram_1h_mb = calculate_buffer_memory()

    return {
        "match_rate_percentage": round(match_rate, 2),
        "avg_processing_latency_ms": round(avg_latency, 4),
        "buffer_ram_usage_records": len(impression_buffer_map) + len(click_buffer_map),
        "current_ram_bytes": current_ram_bytes,
        "estimated_ram_1h_mb": estimated_ram_1h_mb,
        "successful_matches": metrics["successful_matches_within_10s"],
        "late_clicks": metrics["late_clicks_over_10s"],
        "missed_clicks": metrics["evicted_impressions_unmatched"],
        "total_clicks": total_clicks,
        "total_impressions": metrics["total_impressions_received"]
    }


if __name__ == "__main__":
    import uvicorn
    log_config = uvicorn.config.LOGGING_CONFIG
    log_config["loggers"]["uvicorn.access"]["handlers"] = []
    uvicorn.run("node2_processor:app", host="127.0.0.1", port=5002, reload=False, log_config=log_config)