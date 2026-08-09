# Architecture Document

## System Overview

[Tóm tắt 2-3 câu về kiến trúc hệ thống]

## Architecture Diagram

```mermaid
graph TD
    Input["Camera Input Stream\n(Luồng Dữ liệu Camera Đầu vào)"] --> L1_Node

    subgraph TANG1 ["TẦNG 1: Unified Perception Engine (Động cơ Nhận thức Hợp nhất)"]
        L1_Node["GPU / TensorRT FP16\nShared Backbone (Mạng xương sống dùng chung)\n+ 3 Heads (3 Nhánh đầu ra tối giản)"]
        L1_Out["1. Box 2D (Khung nhận diện) & TSR (Nhận diện Biển báo)\n2. Depth Z (Ước lượng Chiều sâu)\n3. Lane Line Geometry (Hình học Vạch kẻ đường)"]
        L1_Node --> L1_Out
    end

    %% ===== ĐẦU RA TẦNG 1 =====
    L1_Out -->|"ĐẦU RA TẦNG 1:\nMảng tọa độ (Arrays), Giá trị Z, Đường cong Lane"| L2_Node

    subgraph TANG2 ["TẦNG 2: Kinematics Engine (Động cơ Động học)"]
        L2_Node["CPU C++ : Toán học & Vật lý chuyển động\n- ByteTrack (Theo dõi quỹ đạo đa mục tiêu)\n- TTC (Tính thời gian va chạm)\n- Cut-in (Nhận diện hình học tạt đầu)"]
    end

    %% ===== ĐẦU RA TẦNG 2 =====
    L2_Node -->|"ĐẦU RA TẦNG 2:\nMa trận Vector (ID xe, Quỹ đạo 3D, TTC, Cờ Tạt đầu)"| L3_Matrix

    subgraph TANG3 ["TẦNG 3: Priority & Decision Matrix (Ma trận Ưu tiên & Quyết định)"]
        L3_Matrix{"Rule-based\n(Phản xạ cứng dựa trên quy tắc)"}
        
        L3_FastAlert["🔴 FCW - Cảnh báo Khẩn cấp (TTC < 1.0s)\nPhát tiếng BÍP tức thì (0ms)\nGửi cờ MUTE (Tắt tiếng) để chặn Tầng 4"]
        L3_Matrix -- "Báo động Đỏ" --> L3_FastAlert
    end

    %% ===== ĐẦU RA TẦNG 3 =====
    L3_Matrix -->|"ĐẦU RA TẦNG 3:\nGói JSON Ngữ cảnh (Thời tiết, Mật độ, TTC)"| L4_SLM

    subgraph TANG4 ["TẦNG 4: Asynchronous SLM (Mô hình Ngôn ngữ Nhỏ Bất đồng bộ)"]
        L4_SLM["Background Thread (Luồng chạy ngầm)\nModule Phân tích Ngữ cảnh Động"]
        
        L4_Update["Dynamic Thresholding\n(Tính toán & Cập nhật Ngưỡng TTC mới)"]
        L4_TTS["Phát Tiếng Việt Động\nqua TTS (Chuyển văn bản thành giọng nói)"]
        
        L4_SLM -- "Phản hồi Logic" --> L4_Update
        L4_SLM -- "🟡 Cảnh báo Vàng" --> L4_TTS
    end

    %% ===== ĐẦU RA TẦNG 4 VÀ HỆ THỐNG VẬT LÝ =====
    L4_Update -.->|"ĐẦU RA TẦNG 4 (Ngầm):\nTham số Ngưỡng TTC mới"| L3_Matrix
    
    L3_FastAlert -->|"Tín hiệu Xung (Beep)"| Speaker(("🔊 HỆ THỐNG LOA\n(Cảnh báo Vật lý)"))
    L4_TTS -->|"ĐẦU RA ÂM THANH:\nFile Audio Tiếng Việt"| Speaker

    %% Định dạng màu sắc cho từng tầng (Subgraphs)
    style TANG1 fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
    style TANG2 fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
    style TANG3 fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#000
    style TANG4 fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#000
    
    %% Định dạng màu sắc cho các node bên trong
    style Input fill:#f5f5f5,stroke:#9e9e9e,stroke-width:2px,color:#000
    style L1_Node fill:#c8e6c9,stroke:#2e7d32,color:#000
    style L1_Out fill:#c8e6c9,stroke:#2e7d32,color:#000
    style L2_Node fill:#ffe0b2,stroke:#ef6c00,color:#000
    style L3_Matrix fill:#e1bee7,stroke:#7b1fa2,color:#000
    style L3_FastAlert fill:#ffcdd2,stroke:#c62828,stroke-width:2px,color:#000
    style L4_SLM fill:#b3e5fc,stroke:#0288d1,color:#000
    style L4_Update fill:#b3e5fc,stroke:#0288d1,color:#000
    style L4_TTS fill:#fff9c4,stroke:#fbc02d,stroke-width:2px,color:#000
    style Speaker fill:#ffcc80,stroke:#e65100,stroke-width:3px,color:#000
```

## Components

### 1. Frontend (React/Next.js)
- **Purpose:** [mô tả]
- **Key Features:** [danh sách]
- **State Management:** [approach]

### 2. Backend (FastAPI)
- **Purpose:** [mô tả]
- **API Design:** RESTful
- **Authentication:** [JWT/None]

### 3. AI Agent (LangGraph)
- **Agent Type:** [ReAct / Plan-and-Execute / Custom]
- **State:** [mô tả state schema]
- **Nodes:** [danh sách nodes]
- **Tools:** [danh sách tools]
- **Flow:**

```mermaid
graph LR
    START --> A[Node A]
    A --> B{Decision}
    B -->|Yes| C[Node C]
    B -->|No| D[Node D]
    C --> E[END]
    D --> E
```

### 4. Database
- **Type:** [PostgreSQL / SQLite]
- **Tables:** [danh sách]
- **Migrations:** Alembic

### 5. Vector Store
- **Type:** [ChromaDB / FAISS / Pinecone]
- **Embeddings:** [model]
- **Purpose:** [RAG / similarity search]

## Data Flow

1. User gửi request từ Frontend
2. API route nhận và validate input
3. Agent xử lý qua LangGraph pipeline
4. LLM generate response
5. Tools thực thi actions (nếu cần)
6. Response trả về Frontend

## Deployment Architecture

```mermaid
graph LR
    subgraph Docker
        FE[Frontend Container]
        BE[Backend Container]
        DB_C[Database Container]
    end
    FE --> BE --> DB_C
```

## Security

- API keys stored in `.env` (never commit)
- Input validation via Pydantic
- Rate limiting on API endpoints
- CORS configured for frontend domain

## Design Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| Framework | FastAPI | Async, auto-docs, type-safe |
| Agent | LangGraph | Flexible state management |
| Database | [choice] | [reason] |
| Frontend | Next.js | [reason] |
