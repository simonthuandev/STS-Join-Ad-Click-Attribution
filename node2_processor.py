import time
import json
import os
import asyncio
import heapq
from datetime import datetime
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Node 2: Enterprise Stream Processor")

# Bộ đệm có thêm cờ "matched" chống Duplicate
impression_buffer_map = {}  
click_buffer_map = {}       

# Sử dụng Min-Heap để giữ đúng thứ tự Event-Time ngay cả khi Out-of-order
impression_time_heap = []
click_time_heap = []

CHECKPOINT_FILE = "state_checkpoint.json"
processed_records_counter = 0
latest_stream_time = None  

metrics = {
    "total_impressions_received": 0,
    "total_clicks_received": 0,
    "successful_matches_within_10s": 0,
    "late_clicks_over_10s": 0,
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

@app.on_event("startup")
def load_checkpoint_on_startup():
    global impression_buffer_map, click_buffer_map, impression_time_heap, click_time_heap, metrics
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                checkpoint_data = json.load(f)
                impression_buffer_map = checkpoint_data.get("impression_buffer", {})
                click_buffer_map = checkpoint_data.get("click_buffer", {})
                
                # PHỤC HỒI METRICS TỪ CHECKPOINT
                if "metrics" in checkpoint_data:
                    metrics.update(checkpoint_data["metrics"])
                
                for imp_id, data in impression_buffer_map.items():
                    t_ev = datetime.strptime(data["Timestamp"], "%Y-%m-%d %H:%M:%S")
                    heapq.heappush(impression_time_heap, (t_ev, imp_id))
                for imp_id, data in click_buffer_map.items():
                    t_ev = datetime.strptime(data["Timestamp"], "%Y-%m-%d %H:%M:%S")
                    heapq.heappush(click_time_heap, (t_ev, imp_id))
                    
                print(f"[Fault-Tolerance] Phục hồi xong: {len(impression_buffer_map)} Views, Metrics an toàn!")
        except Exception as e:
            print(f"Lỗi đọc checkpoint: {e}")

    asyncio.create_task(periodic_eviction_worker())

def save_checkpoint():
    try:
        # LƯU KÈM METRICS
        checkpoint_data = {
            "impression_buffer": impression_buffer_map, 
            "click_buffer": click_buffer_map,
            "metrics": metrics
        }
        with open(CHECKPOINT_FILE, "w") as f:
            json.dump(checkpoint_data, f, indent=4)
    except Exception as e:
        print(f"Lỗi ghi checkpoint: {e}")

def evict_expired_buffer_optimized():
    global latest_stream_time
    if not latest_stream_time:
        return

    SIMULATED_WINDOW_LENGTH = 15
    evicted_count = 0 

    # Pop từ Min-Heap (Luôn lấy phần tử có thời gian cũ nhất)
    while impression_time_heap:
        t_event, imp_id = impression_time_heap[0]
        if (latest_stream_time - t_event).total_seconds() > SIMULATED_WINDOW_LENGTH:
            heapq.heappop(impression_time_heap)
            if imp_id in impression_buffer_map:
                del impression_buffer_map[imp_id]
                evicted_count += 1
        else:
            break 

    while click_time_heap:
        t_event, imp_id = click_time_heap[0]
        if (latest_stream_time - t_event).total_seconds() > SIMULATED_WINDOW_LENGTH:
            heapq.heappop(click_time_heap)
            if imp_id in click_buffer_map:
                del click_buffer_map[imp_id]
                evicted_count += 1
        else:
            break

    if evicted_count > 0:
        print(f"[Efficient Eviction] Đã dọn dẹp sạch {evicted_count} bản ghi quá hạn khỏi RAM.")

async def periodic_eviction_worker():
    while True:
        try:
            evict_expired_buffer_optimized()
        except Exception as e:
            pass
        # await asyncio.sleep(2)
        await asyncio.sleep(120)

@app.post("/impression")
async def receive_impression(payload: ImpressionPayload):
    global processed_records_counter, latest_stream_time
    t_entry = time.time()
    metrics["total_impressions_received"] += 1
    processed_records_counter += 1
    
    t_curr = datetime.strptime(payload.Timestamp, "%Y-%m-%d %H:%M:%S")
    if not latest_stream_time or t_curr > latest_stream_time:
        latest_stream_time = t_curr

    imp_id = payload.ImpressionID
    
    # CHỐNG DOUBLE-COUNT & CHỐNG TRÙNG LẶP (Duplicate)
    if imp_id not in impression_buffer_map:
        impression_buffer_map[imp_id] = {"Timestamp": payload.Timestamp, "matched": False}
        heapq.heappush(impression_time_heap, (t_curr, imp_id))
    
    status = "Lưu View vào bộ đệm RAM."
    log_color = " [VIEW IN]"
    
    if imp_id in click_buffer_map and not click_buffer_map[imp_id].get("matched"):
        t_clk = datetime.strptime(click_buffer_map[imp_id]["Timestamp"], "%Y-%m-%d %H:%M:%S")
        delta_seconds = (t_clk - t_curr).total_seconds()
        
        impression_buffer_map[imp_id]["matched"] = True
        click_buffer_map[imp_id]["matched"] = True
        
        if 0 <= delta_seconds <= 10:
            metrics["successful_matches_within_10s"] += 1
            status = "MATCH (OUT-OF-ORDER): View đến trễ nhưng tìm thấy Click đang đợi!"
            log_color = " [OUT-OF-ORDER MATCH]"
        else:
            metrics["late_clicks_over_10s"] += 1
            status = f"MATCH FAIL: Out-of-order nhưng quá hạn 10s ({delta_seconds}s)"
            log_color = " [LATE MATCH]"

    if processed_records_counter % 20 == 0:
        save_checkpoint()

    metrics["total_processing_latency_ms"] += (time.time() - t_entry) * 1000
    
    print(f"{log_color} ID: {imp_id} | {status}")
    return {"status": status}

@app.post("/click")
async def receive_click(payload: ClickPayload):
    global processed_records_counter, latest_stream_time
    t_entry = time.time()
    metrics["total_clicks_received"] += 1
    processed_records_counter += 1
    
    t_curr = datetime.strptime(payload.Timestamp, "%Y-%m-%d %H:%M:%S")
    if not latest_stream_time or t_curr > latest_stream_time:
        latest_stream_time = t_curr

    imp_id = payload.ImpressionID
    
    if imp_id not in click_buffer_map:
        click_buffer_map[imp_id] = {"Timestamp": payload.Timestamp, "matched": False}
        heapq.heappush(click_time_heap, (t_curr, imp_id))
    
    status = "WAIT: Click đến trước, đang chờ View!"
    log_color = " [EARLY CLICK]"
    
    if imp_id in impression_buffer_map and not impression_buffer_map[imp_id].get("matched"):
        t_imp = datetime.strptime(impression_buffer_map[imp_id]["Timestamp"], "%Y-%m-%d %H:%M:%S")
        delta_seconds = (t_curr - t_imp).total_seconds()
        
        impression_buffer_map[imp_id]["matched"] = True
        click_buffer_map[imp_id]["matched"] = True
        
        if 0 <= delta_seconds <= 10:
            metrics["successful_matches_within_10s"] += 1
            status = f"MATCH CHUẨN: Khớp View thành công sau {delta_seconds}s"
            log_color = " [MATCHED]"
        else:
            metrics["late_clicks_over_10s"] += 1
            status = f"LATE CLICK: Click đến quá trễ ({delta_seconds}s)"
            log_color = " [LATE CLICK]"

    if processed_records_counter % 20 == 0:
        save_checkpoint()

    metrics["total_processing_latency_ms"] += (time.time() - t_entry) * 1000
    
    print(f"{log_color} ID: {imp_id} | {status}")
    return {"status": status}


@app.get("/get_metrics")
async def get_system_metrics():
    total_clicks = metrics["total_clicks_received"]
    match_rate = (metrics["successful_matches_within_10s"] / total_clicks * 100) if total_clicks > 0 else 0.0
    total_events = metrics["total_impressions_received"] + total_clicks
    avg_latency = (metrics["total_processing_latency_ms"] / total_events) if total_events > 0 else 0.0
    
    return {
        "match_rate_percentage": round(match_rate, 2),
        "avg_processing_latency_ms": round(avg_latency, 4),
        "buffer_ram_usage_records": len(impression_buffer_map) + len(click_buffer_map),
        "successful_matches": metrics["successful_matches_within_10s"],
        "late_clicks": metrics["late_clicks_over_10s"],
        "total_clicks": total_clicks,
        "total_impressions": metrics["total_impressions_received"] # BỔ SUNG
    }

if __name__ == "__main__":
    import uvicorn

    # Cấu hình log_config để tắt uvicorn.access
    log_config = uvicorn.config.LOGGING_CONFIG
    log_config["loggers"]["uvicorn.access"]["handlers"] = []

    # uvicorn.run("node2_processor:app", host="127.0.0.1", port=5002, reload=False)
    uvicorn.run("node2_processor:app", host="127.0.0.1", port=5002, reload=False, log_config=log_config)