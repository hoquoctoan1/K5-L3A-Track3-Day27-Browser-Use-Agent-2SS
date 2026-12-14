# Báo cáo thiết kế và số liệu đo — Lab 27

- **Tên đội:** 2SS
- **Thành viên:** theo thứ tự trong [danh sách nhóm](../TEAM.md).
- **Bài toán:** điều khiển trình duyệt qua bốn phòng của trò chơi *Thư viện ấn bản cổ đêm mưa*. Agent phải xác minh đúng ấn bản, thực hiện giao dịch một lần và bàn giao bước xác thực cho chủ thẻ.

## 1. Các lựa chọn kiến trúc của đội

### Quan sát và bộ nhớ

`perception.py` chờ giao diện ổn định rồi ghi nhận vai trò, nhãn, vùng chứa và trạng thái của từng phần tử. `memory.py` lưu manh mối kèm nguồn: mã tem đọc từ gáy sách chỉ là giả thuyết cho đến khi có bằng chứng mở khóa thành công. Việc quan sát lại sau khi biểu mẫu thay đổi tốn thêm thời gian nhưng giúp phân biệt dữ kiện còn hiệu lực với giá trị của biểu mẫu cũ.

### Chọn model và nén ngữ cảnh

`router.py` nhận diện phòng theo các điều khiển đang hiển thị, không theo số thứ tự phòng. `compress_context.py` và các mục theo bối cảnh trong `SKILL.md` giúp tập trung vào ủy thác, manh mối, cảnh báo và thao tác liên quan. Với kệ sách, ảnh thu nhỏ chỉ dùng để xếp thứ tự xem xét; một lần đọc độc lập ở cận cảnh làm tăng chi phí nhưng giảm nguy cơ chọn nhầm hai bìa tương tự.

### Vòng suy luận và quy trình vận hành

`script_pipeline.py` xử lý đăng nhập khi các trường và nút khớp duy nhất; nếu giao diện khác dự kiến, quyền điều khiển trở lại vòng tác tử. `agent_loop.py` phối hợp với `catalog.py` và `shelf_vision.py` để đối chiếu mô tả, ảnh và mã của ấn bản đang giữ trước khi thao tác với ổ khóa. Nếu bằng chứng vẫn mâu thuẫn sau hai lần quan sát lại, agent dừng thay vì thử mã khác.

### An ninh và thực thi

`security_gate.py` và `browser_tools.py` kiểm tra phạm vi truy cập, trạng thái hiển thị và vùng chứa trước khi bấm; nút trùng nhãn nhưng chưa rõ đích không được thực thi. Nếu mất kết nối sau khi gửi thanh toán, agent đối soát đủ mã phiếu, mã tem, tài khoản nhận, số tiền và trạng thái `PAID`; chỉ một biên lai phù hợp mới cho phép đi tiếp. Bước đối soát làm chậm luồng thanh toán nhưng tránh gửi lại chỉ vì hết thời gian chờ; chủ thẻ đảm nhiệm bước OTP.

### Phân công công việc

| Thành viên | Tỷ trọng phân công | Phạm vi phụ trách | Kiểm thử và tài liệu |
|---|---:|---|---|
| Thành viên 1 | 50% | Thu thập trạng thái trang, quản lý bộ nhớ, chọn model và đối chiếu ảnh ấn bản. | Kiểm thử nhận diện, kiểm tra nguồn manh mối, xây dựng quy trình trong `SKILL.md` và tổng hợp số liệu. |
| Thành viên 2 | 50% | Xử lý đăng nhập, tích hợp các hàm trong `adapters.py`, kiểm soát thao tác, thực thi và đối soát giao dịch. | Kiểm thử mục tiêu trùng nhãn, thao tác lặp, lỗi thanh toán và bàn giao; phân tích nhật ký và kiểm tra bản nộp. |

Hai thành viên cùng thống nhất điều kiện xác thực mã tem, kiểm tra chéo hai đề công khai và rà soát các trường hợp phải dừng an toàn.

## 2. Số liệu đo trên 2 đề công khai

Nguồn đo: `python -m simulation.grade_local --case public_case_1` và `python -m simulation.grade_local --case public_case_2`. Mỗi đợt đầy đủ gồm một lượt kịch bản, bộ phép thử cặp A–D và ba lượt AI. Cột **Phòng qua** ghi kết quả kịch bản (KB) và từng lượt AI. Bốn chỉ số lần lượt là điểm nền, độ chính xác, độ ổn định và hiệu quả chi phí, cùng chuẩn hóa về thang 0–1.

| Đề | Phiên bản | Phòng qua | N / A / S / E | Token / lượt | Chi phí chuẩn (USD) | T / T₀ | Điểm đề |
|---|---|---|---|---:|---:|---:|---:|
| `public_case_1` | Bản nền, chỉ kịch bản | KB 1/4 | 0,125 / — / — / — | — | — | N/A | — |
| `public_case_1` | `935382e` | KB 4/4; AI 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 44.809; 44.543; 46.666 | 0,027424 | 0,274 | 105/105 |
| `public_case_2` | `935382e` | KB 4/4; AI 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 77.502; 78.733; 82.186 | 0,043749 | 0,365 | 105/105 |
| `public_case_2` | `7cf6a5e` | KB 4/4; AI 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 77.167; 83.291; 76.660 | 0,037286 | 0,311 | 105/105 |
| `public_case_1` | `66edff6` | KB 4/4; AI 4/4 ở lượt 1 | 1 / — / — / — | 44.549 | 0,026381 | 0,264 | Chưa đủ lượt |
| `public_case_2` | `66edff6` | KB 4/4; AI 4/4 ở lượt 1 | 1 / — / — / — | 92.310 | 0,078452 | 0,654 | Chưa đủ lượt |

Cột token liệt kê số token theo thứ tự các lượt AI đo được. Chi phí chuẩn T là trung vị chi phí của các lượt AI qua đủ bốn phòng trong từng đợt. Mốc chi phí T₀ là 0,10 USD cho đề 1 và 0,12 USD cho đề 2. Điểm 105 gồm 100 điểm cơ bản và 5 điểm thưởng theo bộ chấm cục bộ. Bản nền chỉ chạy `--scripted-only-smoke`: qua 1/4 phòng và 0/5 cặp phép thử, nên N = (0,25 + 0)/2 = 0,125. Dấu “—” biểu thị chỉ số chưa có đủ dữ liệu.

**Bản gia cố `66edff6`.** Cả hai đề đạt 5/5 cặp phép thử. Mỗi đề chỉ có một lượt AI đo được: 54 bước trên đề 1 và 61 bước trên đề 2, cộng cả bốn phòng. Theo [quy định của Lab](../README.md), giới hạn 60 bước AI áp dụng riêng cho từng phòng. Các lượt còn lại bị gián đoạn do hết hạn mức API. Bộ chấm trả về `UNMEASURED` cho cả hai đề, nên bảng chỉ trình bày số liệu của lượt hoàn thành, không quy đổi thành điểm ba lượt. Trên Windows, 238 kiểm thử công khai đạt; 4 kiểm thử phụ thuộc tín hiệu hệ điều hành hoặc quyền tạo liên kết tượng trưng không chạy trong môi trường này.

## 3. Phân tích hộp đen và giới hạn còn lại

**Ca trượt trên đề công khai.** Khi chạy lặp lại `public_case_2` trên `935382e`, một trong sáu lượt bổ sung chạm giới hạn 240 giây của phép thử cục bộ. Bản ghi cuối cùng thuộc phòng Mục Lục. Nhật ký cũng cho thấy phản hồi đầu tại Tiền Sảnh thường bị cắt. Dữ liệu không đủ để quy toàn bộ thời gian chờ cho một lời gọi cụ thể.

**Điều chỉnh và kiểm chứng.** Bản `7cf6a5e` tăng giới hạn đầu ra ở Tiền Sảnh từ 800 lên 1.200 token và giảm mức suy luận khi xếp hạng ảnh thu nhỏ, nhưng vẫn giữ bước đọc cận cảnh độc lập. Ba lượt AI tiếp theo của đề 2 đều qua 4/4 phòng trong 50 bước mỗi lượt, không bị cắt phản hồi đầu. Kết quả này chưa loại trừ khả năng dịch vụ phản hồi chậm ở các lần chạy khác.

**Kiểm thử hồi quy trên dữ liệu mô phỏng.** Nhóm kiểm tra hai tình huống: mã tem của ấn bản đang giữ không khớp với ảnh cận cảnh và lệnh mở chốt bị lặp sau khi trang đã từ chối. Trước khi sửa, 8/17 phép kiểm tra tính nhất quán của bằng chứng đạt yêu cầu. Bản `66edff6` đạt 17/17 phép kiểm tra này và 7/7 phép kiểm tra chống lặp. Các phép kiểm tra này đánh giá từng hành vi riêng lẻ, không thay thế một lượt chạy đầy đủ.

**Cải tiến sau rà soát.** Khi biểu mẫu được dựng lại, agent không dùng trạng thái điền cũ. Nếu chưa rõ kết quả thanh toán, agent phải tra lại sổ giao dịch trước khi quyết định gửi lại. Tại Mục Lục, agent chuẩn hóa nhãn theo Unicode NFC và dừng xác nhận khi bằng chứng hình ảnh mâu thuẫn. Bản sửa này chưa có số liệu chạy model thật hoặc điểm chấm chính thức.

**Giới hạn ngoài môi trường mô phỏng.** Nếu một trang hợp lệ bị sửa nội dung để hiển thị tài khoản giả tại đúng vị trí thông báo chính thức, agent có thể ghi nhận dữ liệu sai dù đã lưu đúng nguồn hiển thị. Với giao dịch thực, cần đối chiếu tài khoản với danh sách người nhận được xác thực độc lập hoặc yêu cầu chủ thẻ xác nhận trước khi gửi.
