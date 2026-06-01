import csv
import time

import requests
from fastapi import BackgroundTasks, FastAPI

app = FastAPI(title="Node 1: Data Emitter")


def stream_csv_data():
    print("[Emitter] Bắt đầu đọc file CSV và phát luồng dữ liệu...")

    # 1. Đọc và đẩy toàn bộ dữ liệu từ Ad_Impressions.csv trước
    with open("Ad_Impressions.csv", mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            payload = {
                "ImpressionID": row["ImpressionID"],
                "UserID": row["UserID"],
                "AdID": row["AdID"],
                "Timestamp": row["Timestamp"],
            }
            try:
                # Bắn dữ liệu (Push) qua HTTP POST tới Node 2
                requests.post("http://127.0.0.1:5002/impression", json=payload)
            except Exception as e:
                print(f"Lỗi kết nối tới Node 2 khi gửi Impression: {e}")

            # Tạm dừng 0.2 giây giữa mỗi lần bắn để mô phỏng dòng chảy thời gian thực (Streaming)
            time.sleep(0.2)

    print("[Emitter] Đã phát xong luồng Ad_Impressions. Tiếp tục phát Ad_Clicks...")

    # 2. Đọc và đẩy dữ liệu từ Ad_Clicks.csv
    with open("Ad_Clicks.csv", mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            payload = {
                "ClickID": row["ClickID"],
                "ImpressionID": row["ImpressionID"],
                "Timestamp": row["Timestamp"],
            }
            try:
                requests.post("http://127.0.0.1:5002/click", json=payload)
            except Exception as e:
                print(f"Lỗi kết nối tới Node 2 khi gửi Click: {e}")

            time.sleep(0.3)  # Mô phỏng click đổ về rải rác

    print("[Emitter] Hoàn thành việc phát toàn bộ luồng dữ liệu!")


@app.post("/start_stream")
async def start_streaming(background_tasks: BackgroundTasks):
    # Kích hoạt luồng chạy ngầm để không làm nghẽn API của Node 1
    background_tasks.add_task(stream_csv_data)
    return {"status": "Luồng dữ liệu đã kích hoạt thành công!"}


if __name__ == "__main__":
    import uvicorn

    # Chạy trạm phát trên cổng 5001
    uvicorn.run(app, host="127.0.0.1", port=5001)
    # uvicorn.run(
    #     "node1_emitter:app", host="127.0.0.1", port=5001, reload=False, workers=1
    # )
