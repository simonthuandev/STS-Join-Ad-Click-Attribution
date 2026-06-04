# Ad-Click Attribution — Distributed Stream Processing System

> **Đồ án môn: Cơ sở Dữ liệu Phân tán**  
> **Đề tài #113:** Stream-to-Stream Join — "Ad-Click Attribution"  
> **Sinh viên:** Nguyễn Đức Thuận

---

## Giới thiệu

Hệ thống thực hiện **quy kết quảng cáo thời gian thực** (Real-time Ad-Click Attribution) — ghép mỗi lượt nhấp chuột (`Ad_Click`) về đúng lượt hiển thị quảng cáo (`Ad_Impression`) tương ứng, ngay khi dữ liệu chảy vào hệ thống phân tán.

### Vấn đề đặt ra

| Thách thức | Giải pháp áp dụng |
|---|---|
| Luồng dữ liệu vô hạn, không thể lưu toàn bộ | Sliding Window (Event-Time, 1 giờ) — Mục 10.3.1.2 |
| Dữ liệu đến không theo thứ tự (Network Jitter) | Symmetric Hash Join phi chặn — Mục 10.3.1.3 |
| Node xử lý trung tâm bị sập đột ngột | Checkpoint + Upstream Backup — Mục 10.3.3 |
| Ước lượng RAM cần thiết cho buffer | Distributed Cost Model — Mục 4.4.2 |

> Các mục tham chiếu từ: *Özsu & Valduriez — Principles of Distributed Database Systems (4th ed.)*

---

## Kiến trúc hệ thống

```
┌─────────────────────────────────────────────────────────┐
│                   Docker Network                         │
│                                                         │
│  ┌──────────────┐   HTTP/POST    ┌───────────────────┐  │
│  │   Node 1     │ ─────────────► │     Node 2        │  │
│  │  Data        │  (Hash Part.)  │  Stream Processor │  │
│  │  Emitter     │                │  Symmetric Hash   │  │
│  │  :5001       │ ◄── retry ──── │  Join + MinHeap   │  │
│  └──────────────┘   (Upstream    │  Eviction         │  │
│                      Backup)     │  :5002            │  │
│                                  └────────┬──────────┘  │
│                                           │ get_metrics  │
│                                           ▼              │
│                                  ┌───────────────────┐  │
│                                  │     Node 3        │  │
│                                  │  Dashboard        │  │
│                                  │  Streamlit        │  │
│                                  │  :5003            │  │
│                                  └───────────────────┘  │
│                                                         │
│  ┌──────────────┐                                        │
│  │  Log Viewer  │  Dozzle — xem log tất cả node         │
│  │  :8888       │  qua giao diện web                    │
│  └──────────────┘                                        │
└─────────────────────────────────────────────────────────┘
```

### Vai trò từng Node

**Node 1 — Data Emitter (`:5001`)**  
Đọc `Ad_Impressions.csv` và `Ad_Clicks.csv`, sort theo Event-Time, phát luồng bất đồng bộ sang Node 2. Giả lập độ trễ mạng ngẫu nhiên (Network Jitter) để tạo dữ liệu đến không theo thứ tự. Khi Node 2 offline, tự động giữ lại gói tin và retry mỗi 2 giây (Upstream Backup).

**Node 2 — Stream Processor (`:5002`)**  
Trung tâm xử lý. Thực thi thuật toán Symmetric Hash Join với hai Hash Map in-memory và Min-Heap Eviction. Lưu Checkpoint định kỳ (mỗi 20 bản ghi) xuống `state_checkpoint.json`. Khi khởi động lại, tự động phục hồi từ Checkpoint nếu `ENABLE_CHECKPOINT_RECOVERY=true`.

**Node 3 — Dashboard (`:5003`)**  
Hiển thị thời gian thực: Match Rate, Latency, Buffer RAM, dự phóng RAM 1 giờ, và phân tích Attribution. Tự động phát hiện Node 2 offline và hiển thị badge cảnh báo.

**Log Viewer — Dozzle (`:8888`)**  
Giao diện web xem log stream của tất cả container theo thời gian thực, không cần mở terminal.

---

## Cấu trúc thư mục

```
.
├── generate_data.py        # Tạo dataset mẫu (Ad_Impressions.csv, Ad_Clicks.csv)
├── node1_emitter.py        # Node 1: Data Emitter + Upstream Backup
├── node2_processor.py      # Node 2: Stream Processor + Checkpoint
├── node3_dashboard.py      # Node 3: Real-time Dashboard (Streamlit)
├── docker-compose.yml      # Orchestration 3 node + Log Viewer
├── Dockerfile              # Image chung cho cả 3 node Python
├── .env.example            # Template biến môi trường
├── Ad_Impressions.csv      # (sinh ra sau khi chạy generate_data.py)
├── Ad_Clicks.csv           # (sinh ra sau khi chạy generate_data.py)
└── state_checkpoint.json   # (sinh ra tự động trong lúc Node 2 chạy)
```

---

## Yêu cầu

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (bao gồm Docker Compose v2)
- Không cần cài Python hay bất kỳ thư viện nào trên máy host

> **Kiểm tra nhanh:**
> ```bash
> docker --version        # Docker version 24+ 
> docker compose version  # Docker Compose version v2+
> ```

---

## Hướng dẫn chạy

### Bước 1 — Tạo file cấu hình môi trường

```bash
cp .env.example .env
```

Nội dung mặc định của `.env` (có thể giữ nguyên):

```env
# Cổng expose ra localhost cho từng Node
NODE1_HOST_PORT=5001
NODE2_HOST_PORT=5002
NODE3_HOST_PORT=5003

# true  → Node 2 tự phục hồi từ Checkpoint khi khởi động lại
# false → Node 2 luôn khởi động sạch, xóa Checkpoint cũ
ENABLE_CHECKPOINT_RECOVERY=true
```

### Bước 2 — Tạo dataset mẫu

Dataset cần được tạo trước khi khởi động hệ thống. Chạy lệnh sau (dùng Python trên máy host, hoặc qua Docker):

```bash
# Nếu có Python trên máy host:
python generate_data.py

# Nếu không có Python, dùng Docker:
docker run --rm -v $(pwd):/app -w /app python:3.11-slim python generate_data.py
```

Kết quả: hai file `Ad_Impressions.csv` (1.000 dòng) và `Ad_Clicks.csv` (~616 dòng) xuất hiện trong thư mục hiện tại.

### Bước 3 — Khởi động toàn bộ hệ thống

```bash
docker compose up --build
```

> Lần đầu chạy sẽ mất 1–2 phút để build image. Các lần sau chỉ mất vài giây.

Chờ đến khi thấy log tương tự:

```
node2_processor  | INFO:     Application startup complete.
node1_emitter    | INFO:     Application startup complete.
node3_dashboard  | You can now view your Streamlit app in your browser.
```

### Bước 4 — Kích hoạt luồng dữ liệu

Node 1 sẵn sàng nhưng chưa phát luồng cho đến khi nhận lệnh. Gửi lệnh kích hoạt:

```bash
curl -X POST http://localhost:5001/start_stream
```

Kết quả trả về: `{"status": "Đã kích hoạt luồng dữ liệu!"}`

### Bước 5 — Quan sát hệ thống

| Giao diện | URL |
|---|---|
| 📊 Dashboard thời gian thực | http://localhost:5003 |
| 📋 Log Viewer (tất cả node) | http://localhost:8888 |
| 🔌 Node 1 API docs | http://localhost:5001/docs |
| 🔌 Node 2 API docs | http://localhost:5002/docs |

---

## Kịch bản thử nghiệm Fault Tolerance

Đây là phần minh chứng kỹ thuật chịu lỗi của hệ thống.

### Kill Node 2 (giả lập server xử lý sập)

Mở terminal mới và chạy:

```bash
docker stop node2_processor
```

**Quan sát:**
- Log Viewer (`:8888`) → Node 1 xuất hiện liên tục `[ERROR] Node 2 gặp lỗi! Giữ lại gói...` — đây là Upstream Backup đang hoạt động, không có dữ liệu nào bị mất.
- Dashboard (`:5003`) → Badge góc trên phải chuyển sang `Node 2 — Offline`.

### Khởi động lại Node 2 (phục hồi từ Checkpoint)

```bash
docker start node2_processor
```

**Quan sát:**
- Log Node 2: `[Fault-Tolerance] Phục hồi thành công từ Checkpoint!` — toàn bộ trạng thái buffer và metrics được nạp lại.
- Log Node 1: tự động xả hàng đợi Upstream Backup về Node 2.
- Dashboard: Match Rate tiếp tục tăng từ đúng điểm trước khi sập, không reset về 0.

### Khởi động sạch (không phục hồi Checkpoint)

Để kiểm tra hành vi khởi động từ đầu:

```bash
# Trong file .env, đổi:
ENABLE_CHECKPOINT_RECOVERY=false

docker compose restart node2_processor
```

Node 2 sẽ log: `[System] Khởi động hệ thống SẠCH (Fresh Start)` và xóa file checkpoint cũ.

---

## Dừng hệ thống

```bash
# Dừng và giữ lại container (có thể start lại nhanh):
docker compose stop

# Dừng và xóa hoàn toàn container:
docker compose down

# Xóa cả image đã build (dọn dẹp hoàn toàn):
docker compose down --rmi all
```

---

## Các chỉ số theo dõi trên Dashboard

| Chỉ số | Ý nghĩa |
|---|---|
| **Match Rate (%)** | % Click được ghép với Impression trong vòng ≤ 10 giây |
| **Avg Latency (ms)** | Thời gian xử lý trung bình mỗi sự kiện tại Node 2 |
| **Current Buffer RAM** | RAM thực tế đang dùng cho các bản ghi chưa được ghép |
| **Projected RAM 1h** | Dự phóng RAM nếu giữ tốc độ hiện tại trong 1 giờ — công thức `λ × W × α × size` (Mục 4.4.2) |
| **Evicted Impressions** | Số Impression bị cửa sổ 1 giờ xóa trước khi tìm được Click khớp |

---

## Ghi chú kỹ thuật

**Dataset được thiết kế với 3 nhóm click:**
- 70% click đến trong 1–9 giây → **Match hợp lệ**
- 20% click đến sau 15–300 giây → **Late Click** (tìm thấy nhưng ngoài Match Window 10s)
- 10% click đến sau 3700–4000 giây → **Evicted** (Impression đã bị window 1 giờ xóa)

**`state_checkpoint.json`** được ghi mỗi 20 sự kiện và khi Node 2 tắt. File này nên được giữ lại nếu muốn test kịch bản phục hồi. Xóa file này tương đương với `ENABLE_CHECKPOINT_RECOVERY=false`.

