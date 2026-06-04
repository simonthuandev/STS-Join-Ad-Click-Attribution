import csv
import asyncio
import random
from datetime import datetime
import os
import httpx # Dùng thư viện async HTTP để không block luồng
from fastapi import BackgroundTasks, FastAPI

NODE2_NODES = os.getenv("NODE2_NODES", "http://127.0.0.1:5002").split(",")
NODE_COUNT = len(NODE2_NODES) 

app = FastAPI(title="Node 1: Realistic Network Emitter")

async def send_payload_with_jitter(client, target_url, endpoint, payload, jitter_delay):
    if jitter_delay > 0:
        print(f"[Network Jitter] Gói tin IMP_ID: {payload.get('ImpressionID')} bị lag mạng {jitter_delay}s...")
        await asyncio.sleep(jitter_delay)
        
    while True:
        try:
            await client.post(f"{target_url}/{endpoint}", json=payload, timeout=2.0)
            print(f"[Sent] {endpoint.upper()} -> IMP_ID: {payload.get('ImpressionID')} lúc {payload['Timestamp']}")
            break
        except Exception as e:
            print(f"[ERROR] Node 2 gặp lỗi! Giữ lại gói {endpoint.upper()} -> IMP_ID: {payload.get('ImpressionID')}")
            await asyncio.sleep(2.0)

async def stream_interleaved_data():
    print("[Emitter] Bắt đầu gộp và phát luồng (Simulating Network Delay)...")
    combined_stream = []

    with open("Ad_Impressions.csv", mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            combined_stream.append({
                "type": "impression",
                "Timestamp_obj": datetime.strptime(row["Timestamp"], "%Y-%m-%d %H:%M:%S"),
                "payload": row
            })

    with open("Ad_Clicks.csv", mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            combined_stream.append({
                "type": "click",
                "Timestamp_obj": datetime.strptime(row["Timestamp"], "%Y-%m-%d %H:%M:%S"),
                "payload": row
            })

    # Sort chuẩn xác theo Event-Time
    combined_stream.sort(key=lambda x: x["Timestamp_obj"])

    async with httpx.AsyncClient() as client:
        for event in combined_stream:
            payload = event["payload"]
            endpoint = event["type"]

            imp_id = payload.get("ImpressionID")
            # Dùng abs() để tránh số âm trong Python, % NODE_COUNT để tìm vị trí Node
            node_index = abs(hash(imp_id)) % NODE_COUNT 
            target_url = NODE2_NODES[node_index]
            
            # Cố tình làm trễ ngẫu nhiên vài lượng Click để tạo Out-of-order data thực tế
            jitter_delay = 0
            rand_chance = random.random()

            if endpoint == "impression" and rand_chance < 0.15:
                # KỊCH BẢN 1: Kẹt gói tin View (Lag 5-10s)
                jitter_delay = random.randint(5, 10)
                
            elif endpoint == "click" and rand_chance < 0.10:
                # KỊCH BẢN 2: Kẹt gói tin Click (Lag 2-6s)
                jitter_delay = random.randint(2, 6)

            # Kích hoạt task gửi bất đồng bộ (Fire-and-forget), không chờ đợi để mô phỏng mạng song song
            asyncio.create_task(send_payload_with_jitter(client, target_url, endpoint, payload, jitter_delay))
            
            # Dòng thời gian chảy liên tục
            await asyncio.sleep(1)

@app.post("/start_stream")
async def start_streaming():
    asyncio.create_task(stream_interleaved_data())
    return {"status": "Đã kích hoạt luồng dữ liệu!"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("node1_emitter:app", host="127.0.0.1", port=5001, reload=False)
