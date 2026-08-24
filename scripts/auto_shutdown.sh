#!/bin/bash

# Thư mục chứa file ghi nhận hoạt động (được mount vào docker)
ACTIVITY_FILE="/home/ubuntu/RoadWatch/edge_agent/last_activity.txt"
TIMEOUT=900 # 15 phút (tính bằng giây)

# Kiểm tra uptime của máy tính (phải bật ít nhất 15 phút thì mới xét tắt)
UPTIME=$(cat /proc/uptime | awk '{print int($1)}')
if [ "$UPTIME" -lt "$TIMEOUT" ]; then
    echo "Server just booted up. Uptime is $UPTIME seconds. Skipping shutdown."
    exit 0
fi

# Nếu file activity chưa được tạo, có nghĩa là server chưa từng nhận request kể từ lúc boot.
if [ ! -f "$ACTIVITY_FILE" ]; then
    echo "No activity file found. Initiating shutdown."
    sudo shutdown -h now
    exit 0
fi

LAST_ACTIVITY=$(cat "$ACTIVITY_FILE")
CURRENT_TIME=$(date +%s)

# Tính thời gian idle
IDLE_TIME=$(echo "$CURRENT_TIME - $LAST_ACTIVITY" | bc -l | awk '{print int($1)}')

echo "Idle time: $IDLE_TIME seconds"

if [ "$IDLE_TIME" -gt "$TIMEOUT" ]; then
    echo "Idle time exceeded 15 minutes. Shutting down."
    sudo shutdown -h now
else
    echo "Server is still active."
fi
