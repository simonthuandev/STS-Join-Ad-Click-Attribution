import csv
import random
import uuid
from datetime import datetime, timedelta

NUM_IMPRESSIONS = 1000
START_TIME = datetime(2026, 5, 29, 12, 0, 0)
impressions, clicks = [], []

print("Đang khởi tạo dữ liệu mẫu...")

for i in range(NUM_IMPRESSIONS):
    imp_id = str(uuid.uuid4())[:8]
    user_id = f"User_{random.randint(1000, 9999)}"
    ad_id = f"Ad_{random.randint(10, 99)}"
    
    START_TIME += timedelta(seconds=random.randint(1, 5))
    imp_time = START_TIME
    
    impressions.append([imp_id, user_id, ad_id, imp_time.strftime("%Y-%m-%d %H:%M:%S")])
    
    if random.random() < 0.60:
        click_id = str(uuid.uuid4())[:8]
        rand_case = random.random()
        if rand_case < 0.70:
            click_delay = random.randint(1, 9)
        elif rand_case < 0.90:
            click_delay = random.randint(15, 300)
        else:
            click_delay = random.randint(3700, 4000)
            
        click_time = imp_time + timedelta(seconds=click_delay)
        clicks.append([click_id, imp_id, click_time.strftime("%Y-%m-%d %H:%M:%S")])

with open('Ad_Impressions.csv', mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['ImpressionID', 'UserID', 'AdID', 'Timestamp'])
    writer.writerows(impressions)

with open('Ad_Clicks.csv', mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['ClickID', 'ImpressionID', 'Timestamp'])
    writer.writerows(clicks)

print("Hoàn thành tạo dữ liệu!")