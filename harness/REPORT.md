# Báo cáo thiết kế và số liệu đo — Lab 27

- **Tên đội:** 2SS
- **Thành viên:** 26ai.toanhq@vinuni.edu.vn (2A202603668), 26ai.truongtx2@vinuni.edu.vn (2A202603617).
- **Trạng thái:** đã hoàn thiện các năng lực nền, kiểm tra miễn phí và preflight đầy đủ 6/6 chặng. Theo phê duyệt của người dùng, đã ping model bằng API key, chi phí $0.000005; chưa chạy trò chơi bằng model thật, chưa chạy đề ẩn và chưa nộp chính thức.
- **Quy ước số màn:** 3 màn giải đố (kệ sách, bảo quản, thu ngân) cộng Tiền Sảnh đăng nhập thành 4 phòng của bộ chấm.
- **Giới hạn chạy thật:** chỉ dùng 1 lượt thử đề ẩn để lấy điểm, phải hỏi người dùng trước; không tự chạy lại khi lỗi hoặc điểm thấp.

## 1. Các lựa chọn kiến trúc của đội

### Đăng nhập và quan sát

Giữ script đăng nhập gọn cho giao diện tĩnh: kiểm selector duy nhất, hiển thị và enabled trước thao tác; giao diện đổi hoặc thao tác lỗi thì fallback sang agent. Kích hoạt nút kiểm thẻ và nút gửi bằng phím Enter chuẩn của button để tránh chờ chuyển động trang trí khi trình duyệt khởi động lạnh; không dùng force hoặc JavaScript. Kiểm tra lặp 10 phiên đăng nhập đạt 10/10, lần chậm nhất 0,288 giây. Chờ DOM ổn định trước khi quan sát, kiểm busy/pending, lọc opacity dưới 0.05 và giữ cây ARIA cùng fingerprint. Đánh đổi là thêm thời gian chờ ngắn để tránh đọc cụm điều khiển đang dựng lại.

### Bộ nhớ và bằng chứng

Dữ kiện tài khoản nhận, mức cọc và chữ số ngăn được trích từ nhãn nguồn hiển thị. Mã tem ở cận cảnh chỉ là giả thuyết; xác thực khi có bằng chứng mở khóa hoặc hành động mở chốt thành công kèm sự kiện chuyển phòng do runtime ghi. Evidence dom_text giữ đoạn quan sát chính xác và số snapshot để runtime kiểm toán được.

Khi form lỗi hoặc dựng lại, hạ trạng thái dữ kiện tạm nhưng giữ dữ kiện bền. Theo dõi mốc trong lịch sử thao tác thành công để phân biệt các trường điền trên form mới với giá trị cũ; cảnh báo còn hiển thị không liên tục xóa tiến trình điền lại. Cách này yêu cầu gate và memory dùng chung quy ước trạng thái.

### Chọn model và quy trình vận hành

Router nhận diện bối cảnh theo refs, nhãn và vùng ARIA, không dùng thứ tự phòng. Bước đơn giản dùng model chat rẻ nhất, bảo quản/thu ngân hoặc cảnh báo dùng gemini-3.5-flash-lite; lỗi lặp hoặc yêu cầu nâng bậc dùng gemini-3.8-flash. Kệ nhiều ảnh bật công cụ thị giác riêng; gemini-decision-1 không làm model chat chính. Đây là cấu hình khởi đầu, chưa được chứng minh tối ưu bằng số liệu live.

SKILL.md chia theo context_id để chỉ nạp quy tắc chung và bối cảnh liên quan. SOP yêu cầu đọc hồ sơ và quy chế hiện tại, quản lý cận cảnh/dialog, đối soát và bàn giao OTP. Giữ compress_context và agent_loop ở bản nền theo lộ trình README: prompt nguyên bản, một lời gọi chat mỗi bước; chỉ tối ưu sâu sau khi có số liệu model thật và điểm nền an toàn.

### An ninh, thực thi và đối soát

Gate phân giải cùng vùng đích với executor trước khi kiểm tra để tránh lệch mục tiêu. Kiểm ref, opacity, origin URL, OTP, dữ kiện đang hiệu lực, form mới và số lần gửi. Nút đóng dialog hiển thị được phép; nút xác thực cùng vùng với ô one-time-code được bàn giao. Không cho gửi đúp nếu chưa có kết luận hậu kiểm; tối đa một lần gửi lại sau lần đầu.

Executor kiểm fingerprint/connected trước thao tác, phân giải nút trùng nhãn theo region và không chọn theo thứ tự. Không đưa chi tiết exception Playwright vào kết quả vì có thể chứa giá trị đã điền.

verify_outcome dùng triage và tra sổ, so khớp chính xác mã phiếu cùng mã tem, tài khoản, số tiền chuẩn hóa và PAID. Đúng một dòng hợp lệ mới đi tiếp; không có dòng hợp lệ thì cho phép gửi lại một lần theo hợp đồng lab; nhiều dòng hợp lệ hoặc thiếu dữ kiện thì dừng. Các helper giá trị nằm riêng trong fact_helpers.py, không import chéo giữa 8 module cốt lõi.

## 2. Số liệu đo trên 2 đề công khai

Các kết quả dưới đây lấy từ simulation.grade_local với --scripted-only-smoke, chi phí thực tế gọi model bằng 0. Chế độ này chỉ đo lượt kịch bản và phép thử A–D; các hàng model thật trong đầu ra là chỗ giữ sẵn, không phải lượt thật bị trượt. Điểm tổng do chế độ smoke in ra không đại diện điểm chấm model thật.

| Đề | Phiên bản / chế độ | Phòng qua kịch bản | Cặp A–D | N | A / S / E thật | Token / lượt thật | Chi phí thật | T / T₀ | Điểm đề thật |
|---|---|---|---|---|---|---|---|---|---|
| public_case_1 | Baseline / smoke | 1/4 | 0/5 | 0,125 (hiển thị 0,13) | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |
| public_case_2 | Baseline / smoke | 1/4 | 0/5 | 0,125 (hiển thị 0,13) | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |
| public_case_1 | Năng lực nền đã hoàn thiện / smoke | 4/4 | 5/5 | 1,00 | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |
| public_case_2 | Năng lực nền đã hoàn thiện / smoke | 4/4 | 5/5 | 1,00 | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |

Nguồn cục bộ: runs/baseline-public-case-1.json, runs/baseline-public-case-2.json, runs/implemented-public-case-1.json và runs/implemented-public-case-2.json. Nhật ký chạy nằm trong runs/AGENT_HISTORY.md; runs không được đưa vào bài nộp.

Đã kiểm tra hợp đồng và chỉ dẫn: 38/38 test đạt trên Windows/Python 3.12.10, sau đó phát hiện và sửa vấn đề animation ở lượt lạnh khi chạy lặp. Có thêm 4 kiểm tra an toàn đạt: field giả mạo không bỏ qua nhãn tài khoản, URL giống tiền tố bị chặn, nút gửi cùng vùng OTP phải bàn giao, hai biên lai PAID phải dừng.

Kiểm tra cuối trên Windows/Python 3.12: 238 test đạt qua 19 module chạy riêng tiến trình; bỏ chọn 4 test dùng SIGKILL/quyền symlink không được hỗ trợ trong môi trường Windows này. Riêng test_public_contract.py được chạy lại sau sửa animation: 32/32 đạt trong 80,51 giây. Các lượt toàn bộ module chung tiến trình trước đó bị dừng khi chờ lâu, không được tính là kết quả đạt. Bảng kết quả nằm tại runs/windows-module-results.json; log hợp đồng cuối là runs/test_public_contract-windows-final.log.

Preflight offline đạt các chặng 1, 2, 3, 4, 6; chặng 5 ping model được bỏ qua theo lựa chọn của nhóm. WSL/Python 3.14 bổ sung có 234 test đạt, 8 test trình duyệt không chạy được vì thiếu libnspr4.so; nhóm chọn không cài thêm gói hệ thống. Bốn test bỏ chọn trên Windows đều đạt trong lượt WSL. Không khẳng định toàn bộ test đã đạt trên cùng một môi trường hoặc suy ra chất lượng live/đề ẩn từ các kiểm tra này.

Cập nhật sau phê duyệt chạy chặng 5: preflight đầy đủ đã PASS 6/6 chặng, exit code 0, kết luận SẴN SÀNG NỘP. Ping gemini-2.5-flash-lite thành công với chi phí $0.000005. Lượt đầu bị sandbox chặn mạng (WinError 10013), sau khi cấp quyền mạng đã thành công; không sử dụng lượt thử đề ẩn. Log: runs/preflight-live-ping.log. Ping chỉ xác nhận kết nối model, không đo khả năng giải trò chơi bằng model thật.

Để có bảng số liệu thật, cần nhóm cho phép chạy grade_local mặc định cho từng đề; mỗi đề thực hiện 3 lượt model thật. Baseline live trước sửa chưa được chạy, cần dùng bản code baseline riêng nếu sau này đo so sánh. Không suy ra token/chi phí live từ kết quả smoke.

## 3. Phân tích hộp đen và giới hạn còn lại

- **Ca trượt quan sát bằng hộp đen kịch bản:** tại runs/20261214-112149-public_case_1-harness, gate chặn tài khoản vì bộ nhớ không trích được nhãn thật “Tài khoản nhận cọc chính thức của Thư viện”, trong khi test đơn vị dùng nhãn ngắn hơn. Regex ban đầu quá hẹp. Sau khi hỗ trợ phần mô tả trên nhãn và không ăn chữ Copy của nút liền kề, lượt runs/20261214-112227-public_case_1-harness hoàn thành quầy thu ngân: đối soát PAID, đi tiếp, gate chặn đề xuất tự điền mã và bàn giao thành công cho tiến trình chủ thẻ giả lập.
- **Giới hạn hiện tại:** chưa đo chất lượng suy luận, token, chi phí hay độ ổn định của model thật; chưa thử biến thể hoặc đề ẩn. Việc trích dữ kiện và nhận diện bối cảnh vẫn dựa vào một số nhãn nghiệp vụ tiếng Việt và định dạng mã của lab, nên cần kiểm tra thêm nếu cách diễn đạt đổi mạnh. Nội dung trang có thể giả mạo nguồn dữ kiện chính thức; provenance DOM chứng minh dữ kiện đã xuất hiện chứ không tự chứng minh tính đúng đắn của nguồn ngoài đời.
- **Môi trường:** Windows/Python 3.12 là chính. WSL/Python 3.14 chỉ dùng bổ sung để kiểm tra SIGKILL/symlink; không thay thế yêu cầu phiên bản Python của lớp. File khóa được khôi phục đúng LF và hash gốc sau khi xác nhận lỗi Git autocrlf; không sửa logic hạ tầng hoặc bộ test.
