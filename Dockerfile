FROM python:3.11-slim

WORKDIR /app

# Lớp 1: Copy file requirements vào trước
COPY requirements.txt .

# Lớp 2: Cài đặt các thư viện từ requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Lớp 3: Copy toàn bộ mã nguồn vào sau
COPY . .

# Giữ container luôn mở rộng
CMD ["bash"]