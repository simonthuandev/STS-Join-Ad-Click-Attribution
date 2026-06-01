import csv
import random
import uuid
from datetime import datetime, timedelta

# Cấu hình số lượng dữ liệu mẫu mô phỏng
NUM_IMPRESSIONS = 1000
START_TIME = datetime(2026, 5, 29, 12, 0, 0) # Giả định thời điểm hệ thống bắt đầu chạy

impressions = []
clicks = []

print("Đang khởi tạo dữ liệu mẫu cho Topic 113...")

for i in range(NUM_IMPRESSIONS):
    # 1. Tạo dữ liệu lượt xem quảng cáo (Ad_Impressions)
    imp_id = str(uuid.uuid4())[:8] # Sử dụng chuỗi ngắn 8 ký tự cho dễ nhìn khi hiển thị
    user_id = f"User_{random.randint(1000, 9999)}"
    ad_id = f"Ad_{random.randint(10, 99)}"
    
    # Giả lập các lượt xem xuất hiện liên tục cách nhau từ 1 đến 5 giây
    START_TIME += timedelta(seconds=random.randint(1, 5))
    imp_time = START_TIME
    
    impressions.append([imp_id, user_id, ad_id, imp_time.strftime("%Y-%m-%d %H:%M:%S")])
    
    # 2. Giả lập hành vi Click (Đặt tỷ lệ người dùng click là 60%)
    if random.random() < 0.60:
        click_id = str(uuid.uuid4())[:8]
        
        # Cài cắm sẵn 3 kịch bản thực tế để kiểm thử (Test) hệ thống:
        rand_case = random.random()
        if rand_case < 0.70:
            # Kịch bản A: Click hợp lệ (Xảy ra trong vòng 1-9 giây sau khi xem)
            click_delay = random.randint(1, 9)
        elif rand_case < 0.90:
            # Kịch bản B: Click bị trễ do mạng lag (Xảy ra từ 15 giây đến 5 phút sau khi xem)
            click_delay = random.randint(15, 300)
        else:
            # Kịch bản C: Click cực trễ (Xảy ra sau hơn 1 giờ)
            click_delay = random.randint(3700, 4000)
            
        click_time = imp_time + timedelta(seconds=click_delay)
        clicks.append([click_id, imp_id, click_time.strftime("%Y-%m-%d %H:%M:%S")])

# Xáo trộn danh sách Clicks để giả lập dữ liệu truyền qua mạng phân tán bị bất tuần tự (Out-of-order)
random.shuffle(clicks)

# Ghi dữ liệu ra file Ad_Impressions.csv
with open('Ad_Impressions.csv', mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['ImpressionID', 'UserID', 'AdID', 'Timestamp'])
    writer.writerows(impressions)

# Ghi dữ liệu ra file Ad_Clicks.csv
with open('Ad_Clicks.csv', mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['ClickID', 'ImpressionID', 'Timestamp'])
    writer.writerows(clicks)

print("Hoàn thành! Đã tạo thành công 2 file 'Ad_Impressions.csv' và 'Ad_Clicks.csv'.")
