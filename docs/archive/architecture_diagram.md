# RoadWatch Architecture Diagram — Archive Reference

Tài liệu này thay thế sơ đồ AI Agent generic của template bằng snapshot kiến
trúc RoadWatch dùng để đối chiếu. Bản authoritative luôn là
`docs/ARCHITECTURE.md` và source code runtime.

```mermaid
graph LR
    Input[Video replay hoặc camera trước] --> Perception
    subgraph Edge[Edge / local runtime]
        Perception[YOLO object + traffic sign + YOLOP/TwinLiteNet]
        Perception --> Tracking[Track IDs và temporal evidence]
        Tracking --> Risk[Risk Engine: FCW VRU cut-in cross-traffic LDW]
        Risk --> Context[Traffic Context v1: normal/dense]
        Context --> Governor[AlertGovernor: severity dedupe cooldown]
        Governor --> Audio[Audio owner: beep + Piper TTS]
        Governor --> Events[Canonical events/evidence]
    end
    Events --> API[FastAPI status/event/media API]
    Audio --> HUD[Driver HUD / AAOS HMI]
    API --> UI[Engineer Dashboard]
    SLM[Optional SLM explanation] -. asynchronous, non-critical .-> Events
```

## Luồng dữ liệu

1. Ingest tạo frame có timestamp và session identity.
2. Ba model perception độc lập phát hiện object/sign/lane.
3. Tracking và image-space motion tạo evidence theo thời gian.
4. Risk Engine chỉ sinh event khi có path conflict hoặc temporal evidence.
5. Traffic Context giảm audio trong dense traffic nhưng không hạ critical alert.
6. AlertGovernor tạo canonical event dùng chung cho banner, TTS và history.
7. API phục vụ HUD/Engineer; SLM chỉ tạo explanation bất đồng bộ.

## Guardrails

- Không có actuator command.
- Không coi TTC mét/GPS/CAN là ground truth khi chưa calibration.
- Nếu candidate, SLM hoặc context engine lỗi, baseline deterministic vẫn hoạt động.
