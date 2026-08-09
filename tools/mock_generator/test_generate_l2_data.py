from generate_l2_data import generate_l2_approaching_scenario

def test_l2_logic():
    print("Bắt đầu chạy Test Case kiểm tra Dữ liệu Mock TẦNG 2...")
    data = generate_l2_approaching_scenario(num_frames=150, start_depth=60.0)
    
    assert len(data) == 150, "Lỗi: Số lượng frame không khớp"
    
    fcw_triggered_at_end = False
    warning_triggered = False
    
    for i, frame in enumerate(data):
        assert "tracked_objects" in frame, f"Lỗi ở frame {i}: Thiếu tracked_objects"
        assert "system_alerts" in frame, f"Lỗi ở frame {i}: Thiếu system_alerts"
        
        obj = frame["tracked_objects"][0]
        kinematics = obj["kinematics"]
        
        # Kiểm tra tồn tại các trường tiêu chuẩn ADAS
        assert "track_id" in obj, "Thiếu track_id"
        assert "ttc" in kinematics, "Thiếu ttc"
        assert "relative_velocity_z" in kinematics, "Thiếu relative_velocity_z"
        assert "hazard_level" in kinematics, "Thiếu hazard_level"
        
        # Test logic Hazard Level và FCW Trigger
        ttc = kinematics["ttc"]
        hazard = kinematics["hazard_level"]
        fcw = frame["system_alerts"]["trigger_fcw"]
        
        if ttc <= 1.0:
            assert hazard == "critical", f"Lỗi logic: TTC={ttc} nhưng hazard={hazard} (Phải là critical)"
            assert fcw is True, f"Lỗi logic: TTC={ttc} nhưng không kích hoạt FCW cờ"
            fcw_triggered_at_end = True
        elif ttc <= 2.5:
            assert hazard == "warning", f"Lỗi logic: TTC={ttc} nhưng hazard={hazard} (Phải là warning)"
            assert fcw is False, "Lỗi logic: Không được trigger FCW khi TTC > 1.0"
            warning_triggered = True
        else:
            assert hazard == "safe", f"Lỗi logic: TTC={ttc} nhưng hazard={hazard} (Phải là safe)"
            assert fcw is False, "Lỗi logic: Không được trigger FCW khi an toàn"
            
    assert warning_triggered, "Kịch bản lỗi: Không bao giờ rơi vào trạng thái cảnh báo (warning)"
    assert fcw_triggered_at_end, "Kịch bản lỗi: Không bao giờ rơi vào trạng thái khẩn cấp (FCW)"
        
    print("✅ Passed: Test logic Tính toán Động học (TTC) và Phân loại Cảnh báo an toàn tuyệt đối chính xác!")

if __name__ == "__main__":
    test_l2_logic()
