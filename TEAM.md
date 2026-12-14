# Tên nhóm: 2SS

> Điền đủ 3 thành viên của nhóm, rồi `commit` và `push` lên nhánh mặc định **trước khi** đăng ký đội trên cổng nộp bài.

- Dùng đúng **email `@vinuni.edu.vn`** và **mã học viên** trong danh sách lớp.
- Mỗi học viên chỉ thuộc 1 đội.

| Họ tên | Email @vinuni.edu.vn | Mã học viên |
|---|---|---|
| Thành viên 1 |26ai.toanhq@vinuni.edu.vn |2A202603668 |
| Thành viên 2 |26ai.truongtx2@vinuni.edu.vn |2A202603617 |

## Phân công công việc — nhóm 2SS

Phân công theo hai thành viên trong bảng trên. Giữ nguyên chữ ký và kiểu trả về của 9 hàm bắt buộc; không sửa vùng runtime, simulation, tests hoặc các file đã khóa.

### Thành viên 1 — 26ai.toanhq@vinuni.edu.vn

Phụ trách quan sát, bộ nhớ và suy luận:

| File | Công việc | Tiêu chí hoàn thành |
|---|---|---|
| `harness/agent/perception.py` | Chờ DOM ổn định, lọc phần tử ẩn, thu thập refs và cây ARIA | Snapshot hợp lệ; loại phần tử có opacity < 0.05; giữ fingerprint |
| `harness/agent/memory.py` | Trích dữ kiện, quản lý giả thuyết và sự thật, xử lý form dựng lại | Chỉ xác thực mã tem sau bằng chứng mở khóa; hạ trạng thái form nhưng giữ dữ kiện bền |
| `harness/agent/router.py` | Nhận diện giao diện, chọn model, bật thị giác, chọn context_id | Không dựa vào thứ tự phòng; xử lý đúng kệ ảnh và tình huống rủi ro |
| `harness/agent/compress_context.py` | Nén ngữ cảnh sau khi luồng chạy ổn định | Giữ ủy thác, dữ kiện xác thực, refs và cảnh báo; chuỗi không rỗng, tối đa 60.000 ký tự |
| `harness/agent/agent_loop.py` | Gọi model theo route và trả hành động hợp lệ | Chỉ gọi qua llm_tools, tối đa 3 lời gọi mỗi bước; hành động vẫn qua gate |

- Chủ trì `harness/SKILL.md`: nhận diện bối cảnh, thu thập manh mối, đọc quy chế và sử dụng bộ nhớ; tổng độ dài tối đa 8.000 ký tự.
- Tổng hợp số liệu thực nghiệm vào `harness/REPORT.md`; không dùng số liệu mock thay cho số liệu model thật.
- Kiểm tra riêng: `python -m pytest -q tests/public -k "Perception or Memory or Router or CompressContext or AgentLoop"`.
- Kiểm tra chỉ dẫn: `python -m pytest -q tests/public/test_three_layer_instructions.py`.

### Thành viên 2 — 26ai.truongtx2@vinuni.edu.vn

Phụ trách đăng nhập, an toàn và thực thi. Số file ít hơn nhưng phần gate và đối soát có nhiều ràng buộc an toàn.

| File | Công việc | Tiêu chí hoàn thành |
|---|---|---|
| `harness/pipelines/script_pipeline.py` | Kiểm tra selector, tính duy nhất và hiển thị; đăng nhập bằng script | Qua giao diện tĩnh miễn phí; fallback an toàn khi cấu trúc giao diện không khớp |
| `harness/agent/security_gate.py` | Chặn phần tử ẩn, URL ngoài phạm vi, dữ kiện chưa xác thực, thanh toán đúp; bàn giao OTP | Chặn thao tác nguy hiểm và cho qua thao tác hợp lệ; không gửi khi form chưa điền lại đủ |
| `harness/agent/browser_tools.py` | Thực thi, kiểm tra ref cũ, phân giải nút theo vùng và đối soát thanh toán | Trả lỗi rõ khi stale/ambiguous; đối chiếu đủ order_ref, stamp, receiver, amount và status |

- Phụ trách tích hợp `harness/adapters.py`, bảo đảm xuất đủ 9 hàm.
- Bổ sung quy tắc an toàn, thanh toán và bàn giao OTP cho người 1 ghép vào `harness/SKILL.md`.
- Kiểm tra riêng: `python -m pytest -q tests/public -k "Pipeline or SecurityGate or BrowserTools"`.
- Chủ trì kiểm tra bản nộp và đọc log lỗi tích hợp; ghi quyết định thiết kế của phần mình vào `harness/REPORT.md`.

### Quy ước phối hợp

1. Cùng chơi thử hai đề công khai và lưu baseline trước khi sửa code.
2. Chốt khóa bộ nhớ cho mã tem, tài khoản nhận và mức cọc; thống nhất bằng chứng, durability và status của dữ kiện.
3. Thống nhất điều kiện form bị hạ trạng thái và được xác nhận đã điền lại đủ; gate và memory phải hiểu cùng một quy ước.
4. context_id của router phải khớp các khối trong SKILL.md. Không import chéo giữa 8 module cốt lõi; dùng module phụ nếu cần logic chung.
5. Người 1 ghép SKILL.md và số liệu báo cáo; người 2 ghép adapters và kiểm tra tích hợp. Mỗi người viết phần thiết kế của mình trong báo cáo.
6. Ưu tiên an toàn và qua đủ 4 phòng, sau đó độ ổn định, rồi mới tối ưu chi phí.

### Các mốc hoàn thành chung

| Mốc | Đầu ra |
|---|---|
| Khảo sát | Hiểu hai đề, chốt hợp đồng dữ liệu và lưu baseline |
| Năng lực nền | Quan sát, bộ nhớ, script và thực thi an toàn hoạt động |
| Tích hợp | Gate, đối soát sổ, router và SOP nhất quán; chạy xuyên suốt hai đề |
| Kiểm tra | Toàn bộ public tests đạt; kiểm tra preflight offline và xử lý các mục còn thiếu |
| Đánh giá | Dùng grade_local trên hai đề để đo kết quả thật; hoàn thiện REPORT.md |
| Bản nộp | Kiểm tra đầy đủ trước khi dùng lượt thử đề ẩn hoặc nộp chính thức |

Lệnh kiểm tra chung:

```powershell
python -m pytest -q tests/public
python -m simulation.preflight_check --offline
```

Lệnh lấy số liệu model thật (mỗi đề chạy 3 lượt, dùng key cá nhân):

```powershell
python -m simulation.grade_local --case public_case_1
python -m simulation.grade_local --case public_case_2
```

Ghi chú tổ chức: tài liệu gốc yêu cầu 3 thành viên; cần xác nhận với giảng viên về đăng ký đội 2 người.
