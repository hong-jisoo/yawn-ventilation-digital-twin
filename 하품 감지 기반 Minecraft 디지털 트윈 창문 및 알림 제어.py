# -*- coding: utf-8 -*-
"""
Mobius MQTT 알림 → 하품 감지 기반 Minecraft 디지털 트윈 창문 및 알림 제어 (좌표 보정 + 5초 유지 후 자동 복구)
"""

import json
import threading
import requests
import paho.mqtt.client as mqtt
from mcpi.minecraft import Minecraft

# ========= Mobius / MQTT 설정 =========
MOBIUS_HOST = "192.168.0.2"
HTTP_PORT   = 7579
CSE_BASE    = "Mobius"
CSE_ID      = "Mobius2"

MQTT_HOST   = "192.168.0.2"
MQTT_PORT   = 1883

AE_NAME     = "AIDLab-Test"
AE_ID       = f"S{AE_NAME}"
CLIENT_ID   = "yawn_ventilation_twin"

CNT_NAME    = "facial_recognition"
SUB_RN      = "sub_facial_v2"

# ========= Minecraft 연결 =========
mc = Minecraft.create()

# ========= 좌표 보정 설정 (F3 절대 좌표 -> mcpi 상대 좌표 변환) =========
X_OFFSET = 0
Y_OFFSET = 0
Z_OFFSET = 0

def set_pos_offset(x, y, z, player_name):
    """플레이어의 F3 정수 좌표와 mcpi 좌표의 차이(오프셋) 계산"""
    global X_OFFSET, Y_OFFSET, Z_OFFSET
    player_entity_id = mc.getPlayerEntityId(player_name)
    player_mcpi_position = mc.entity.getTilePos(player_entity_id)

    X_OFFSET = player_mcpi_position.x - x
    Y_OFFSET = player_mcpi_position.y - y
    Z_OFFSET = player_mcpi_position.z - z

    print(f"[OFFSET] X={X_OFFSET}, Y={Y_OFFSET}, Z={Z_OFFSET}")

def correct_pos(x, y, z):
    """F3에서 본 좌표를 mcpi 실제 제어 좌표로 변환"""
    return x + X_OFFSET, y + Y_OFFSET, z + Z_OFFSET

# [중요] 스크립트 실행 순간 aengho 캐릭터가 서 있는 위치의 F3 정수 좌표 (-14, 67, -100) 기준 보정
# 주의: 스크립트 실행 시점에 aengho 캐릭터가 (-14, 67, -100) 자리에 서 있어야 정확히 계산됩니다!
set_pos_offset(-14, 67, -100, "aengho")

# ========= F3 화면에서 확인한 창문 및 다이아 블록 좌표 =========
WINDOW_COORDS = [
    (-11, 68, -101),
    (-11, 68, -100),
    (-11, 68, -99),
]

ALERT_BLOCK_COORDS = [
    (-12, 69, -98),
]

HOLD_SECONDS = 5.0  # 5초 유지 후 자동 복구

# ========= 상태 → 블록 매핑 =========
BLOCK_AIR     = (0, 0)    # 공기 (창문 열림 / 다이아 블록 제거)
BLOCK_GLASS   = (20, 0)   # 일반 유리 블록 (유리판이면 102로 변경)
BLOCK_ALERT   = (57, 0)   # 다이아몬드 블록

restore_timer = None
timer_lock = threading.Lock()

def restore_normal_state(count="0"):
    """5초 경과 후 다이아몬드 블록 제거 및 창문 닫기(유리 복구)"""
    try:
        for (ax, ay, az) in ALERT_BLOCK_COORDS:
            cx, cy, cz = correct_pos(ax, ay, az)
            mc.setBlock(cx, cy, cz, *BLOCK_AIR)

        for (wx, wy, wz) in WINDOW_COORDS:
            cx, cy, cz = correct_pos(wx, wy, wz)
            mc.setBlock(cx, cy, cz, *BLOCK_GLASS)

        mc.postToChat(f"[INFO] 5초 환기 완료 (누적 하품: {count}회) -> 창문 닫힘 및 알림 해제")
        print("[MC] RESTORED -> 다이아 블록 제거 & 창문 닫힘")
    except Exception as e:
        print(f"[MC-RESTORE-ERROR] {e}")

def control_ventilation_twin(raw_msg: str):
    """'yawn:1' 수신 시 지정 위치에 다이아 블록 생성 + 창문 개방 후 5초 타이머 시작"""
    global restore_timer

    if ":" in raw_msg:
        status, count = raw_msg.split(":", 1)
    else:
        status, count = raw_msg, "0"

    if status == "yawn":
        try:
            # 1) 창문 열기 (보정된 좌표로 변환 후 공기 블록 설치)
            for (wx, wy, wz) in WINDOW_COORDS:
                cx, cy, cz = correct_pos(wx, wy, wz)
                mc.setBlock(cx, cy, cz, *BLOCK_AIR)

            # 2) 지정 위치에 다이아몬드 블록 생성 (보정된 좌표로 변환 후 설치)
            for (ax, ay, az) in ALERT_BLOCK_COORDS:
                cx, cy, cz = correct_pos(ax, ay, az)
                mc.setBlock(cx, cy, cz, *BLOCK_ALERT)

            mc.postToChat(f"[ALERT] 하품 감지 (누적 {count}회) -> 5초간 창문 개방 및 환기!")
            print(f"[MC] YAWN (Count: {count}) -> 창문 열림 & 다이아 블록 생성 (5초 유지)")

            # 3) 5초 뒤 원상복구 타이머 시작
            with timer_lock:
                if restore_timer is not None:
                    restore_timer.cancel()
                restore_timer = threading.Timer(HOLD_SECONDS, restore_normal_state, args=[count])
                restore_timer.start()

        except Exception as e:
            print(f"[MC-ERROR] {e}")

# ========= Mobius 구독 생성 =========
def ensure_subscription():
    url = f"http://{MOBIUS_HOST}:{HTTP_PORT}/{CSE_BASE}/{AE_NAME}/{CNT_NAME}"
    headers = {
        "Accept": "application/json",
        "X-M2M-RI": "ri-sub",
        "X-M2M-Origin": AE_ID,
        "Content-Type": "application/vnd.onem2m-res+json; ty=23",
    }
    payload = {
        "m2m:sub": {
            "rn": SUB_RN,
            "enc": {"net": [3]},
            "nu": [f"mqtt://{MQTT_HOST}/{AE_ID}?ct=json"],
            "exc": 0,
        }
    }
    res = requests.post(url, headers=headers, json=payload, timeout=5)
    if res.status_code == 201:
        print("[SUB] created")
    elif res.status_code == 409:
        print("[SUB] already exists -> OK")
    else:
        print(f"[SUB-ERROR] {res.status_code} {res.text}")

# ========= MQTT 콜백 =========
def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        cin = payload["pc"]["m2m:sgn"]["nev"]["rep"]["m2m:cin"]
        raw_msg = str(cin["con"]).strip()
        print(f"[NOTI] Received = {raw_msg}")
        if raw_msg:
            control_ventilation_twin(raw_msg)
    except Exception as e:
        print("[PARSE-ERROR]", e)

# ========= 실행 =========
if __name__ == "__main__":
    ensure_subscription()

    client = mqtt.Client(client_id=CLIENT_ID, clean_session=True)
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, 60)

    topic = f"/oneM2M/req/{CSE_ID}/{AE_ID}/json"
    client.subscribe(topic, qos=0)
    print(f"[MQTT] Subscribed : {topic}")

    client.loop_forever()