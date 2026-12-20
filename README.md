# yawn-ventilation-digital-twin
# Edge AI-Based Yawn Detection & Minecraft Digital Twin Ventilation Control

라즈베리파이 5 기반 MediaPipe 하품 감지와 oneM2M(Mobius/nCube), MQTT, 마인크래프트 디지털 트윈을 연동한 자동 환기 제어 시스템입니다.

## 시스템 구성
- **Edge Device (Raspberry Pi 5):** MediaPipe Face Landmarker (`jawOpen >= 0.60`, 1.5초 지속 판정)
- **IoT Platform (Mobius / nCube):** TCP 소켓(`<EOF>`) → HTTP POST(`cin`) → MQTT Pub/Sub
- **Digital Twin (Minecraft):** 좌표 보정(`set_pos_offset`, `correct_pos`) 및 5초 자동 복구(`threading.Timer`)

## 파일 설명
- `yawn_recognition.py`: 라즈베리파이 실시간 하품 감지 및 nCube 전송 코드
- `하품 감지 기반 Minecraft 디지털 트윈 창문 및 알림 제어.py`: Mobius 구독, MQTT 수신 및 마인크래프트 제어 코드
- `conf.js`: nCube(`thyme.js`) 연동 설정 파일

## 실행 순서
1. **Mobius 서버 및 Mosquitto MQTT 브로커 실행**
2. **마인크래프트 Spigot 서버 실행 및 가상 환경(집·창문) 구성**
   - 마인크래프트 내에 테스트용 **집(유리 창문 포함)을 직접 건축**합니다.
   - `하품 감지 기반 Minecraft 디지털 트윈 창문 및 알림 제어.py`에서 아래 항목을 **본인 월드 좌표(F3 기준)**에 맞게 수정합니다.
     - 플레이어 기준 좌표 (`set_pos_offset`의 `x, y, z` 및 플레이어 이름)
     - 창문 좌표 (`WINDOW_COORDS`)
     - 다이아몬드 알림 블록 좌표 (`ALERT_BLOCK_COORDS`)
3. **PC에서 `하품 감지 기반 Minecraft 디지털 트윈 창문 및 알림 제어.py` 실행**
   - 실행 시 캐릭터는 위에서 설정한 **기준 좌표** 위에 서 있어야 오프셋이 정확히 계산됩니다.
4. **라즈베리파이에서 `node thyme.js` 및 `yawn_recognition.py` 실행**
