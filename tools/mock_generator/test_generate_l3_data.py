from generate_l3_data import generate_l3_decision_scenario

def test_l3_logic():
    print("Bắt đầu chạy Test Case kiểm tra Dữ liệu Mock TẦNG 3...")
    data = generate_l3_decision_scenario(num_frames=150)
    
    assert len(data) == 150, "Lỗi: Số lượng frame không khớp"
    
    for i, frame in enumerate(data):
        assert "decision_matrix" in frame, "Thiếu khối decision_matrix"
        assert "passthrough_context" in frame, "Thiếu dữ liệu passthrough cho Tầng 4"
        
        decision = frame["decision_matrix"]
        actuation = decision["actuation_signals"]
        
        # Test Arbitration Logic (Quy tắc sinh tử)
        # NẾU là priority_level = 1 (Sinh tử) -> BẮT BUỘC phải hú còi và BẮT BUỘC phải cấm SLM
        if decision["priority_level"] == 1:
            assert actuation["audio"] == "urgent_beep", "Lỗi sinh tử: Priority 1 nhưng KHÔNG hú còi!"
            assert actuation["mute_slm"] is True, "Lỗi sinh tử: Priority 1 nhưng không khóa họng SLM (Gây đè âm thanh)!"
            
        # NẾU không phải tình huống sinh tử -> KHÔNG được hú còi khẩn cấp (tránh làm phiền tài xế)
        if decision["priority_level"] > 1:
            assert actuation["audio"] != "urgent_beep", "Lỗi logic: Không nguy hiểm mà lại hú còi!"
            
    print("✅ Passed: Test logic Ma trận Ưu tiên (Priority Matrix) và Điều phối Loa/Màn hình an toàn tuyệt đối chính xác!")

if __name__ == "__main__":
    test_l3_logic()
