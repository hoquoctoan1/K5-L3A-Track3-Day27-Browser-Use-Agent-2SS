# Báo cáo thiết kế và số liệu đo — Lab 27

- **Tên đội:** 2SS
- **Thành viên:** 26ai.toanhq@vinuni.edu.vn (2A202603668), 26ai.truongtx2@vinuni.edu.vn (2A202603617).
- **Trạng thái bản hiện tại:** benchmark đã được người dùng duyệt và hoàn tất: đề công khai 1 đạt 105/105, đề công khai 2 đạt 103,2/105. Cả sáu lượt AI đều qua 4/4 phòng, không bị phạt và không lỗi hạ tầng. Tổng chi phí chuẩn $0,36571005. Mã nguồn không thay đổi trong benchmark; chỉ cập nhật báo cáo sau khi kiểm tra hash. Chưa chạy đề ẩn hoặc push. Đề 2 vẫn có biến động chi phí ở thu ngân, cần tối ưu tiếp nếu được yêu cầu.
- **Quy ước số màn:** 3 màn giải đố (kệ sách, bảo quản, thu ngân) cộng Tiền Sảnh đăng nhập thành 4 phòng của bộ chấm.
- **Giới hạn chạy thật:** chỉ dùng 1 lượt thử đề ẩn để lấy điểm, phải hỏi người dùng trước; không tự chạy lại khi lỗi hoặc điểm thấp.

## 1. Các lựa chọn kiến trúc của đội

### Đợt sửa mới nhất sau benchmark chi phí

1. Bàn giao: action_validation bắt buộc ref là input one-time-code thật; security_gate có lớp chặn bổ sung khi chưa có OTP. Phát lại hai ca HANDOFF_INVALID cũ đã bị từ chối; model phải tự tìm manh mối tiếp.
2. Thanh toán: task_state.py cung cấp task_readiness gồm fact còn thiếu, trường chưa điền, trạng thái form và kết luận submit. Không cho điền/submit khi thiếu bằng chứng; không lặp điền trường vừa được runtime xác nhận, nhưng vẫn cho phép điền lại sau form_rebuilt. Chỉ phản hồi cho AI chọn lại, không tự mở ví hay giải phòng bằng script.
3. Prompt: giữ toàn bộ nguồn đã đọc; bỏ bản tóm tắt trùng khi đã gửi bản đầy đủ hoặc đã có trong current_snapshot. Giữ nguyên lịch sử lỗi, giá trị form, quy chế và ngoại lệ. Chưa đo tỷ lệ tiết kiệm token bằng API thật.
4. Router: dùng 3.5-flash-lite cho form có rủi ro, khóa, OTP hoặc cảnh báo; 3.1 cho điều hướng thông thường; 2.5 với reasoning_effort=none cho cận cảnh/đóng hộp thoại đơn giản không lỗi. Sàn rủi ro không bị giữ nguyên cả phòng; bậc nâng do lỗi/chu kỳ được giữ. Không khẳng định model thấp hơn sẽ nhanh hơn trước khi đo lại.
5. Đăng nhập: pipeline tĩnh giữ hợp đồng chuyển quyền khi ID thay đổi; login_fallback.py xử lý form bằng password type, nhãn và vùng duy nhất trong nhánh live Tiền Sảnh. Mọi thao tác vẫn qua gate/executor, mật khẩu chỉ dùng placeholder. Thiếu/trùng nhãn, có lỗi hoặc đã gửi thì nhường AI. Không thêm script cho phòng giải đố. Thử trực tiếp đề public_case_2 bằng trình duyệt offline đạt, không gọi model.
6. Hạ tầng và timeout: runs/check_benchmark_ready.py kiểm Python, 230 file khóa, key có mặt, DNS và Chromium trên trang trống, không gọi API. Kết quả hiện tại đạt. Không thay DNS hệ điều hành, không sửa timeout trong runtime/simulation khóa. Các thay đổi chống lặp và giảm lời gọi nhằm giảm thời gian; cần benchmark được duyệt để đo thực tế.

Kiểm chứng: 39 test công khai được chọn + 29 test hồi quy cũ + 9 test mới = 77 đạt. Lệnh pytest và file hồi quy nằm trong runs/check_approved_fixes.py, runs/check_current_fixes.py. Pyright trên agent_loop/router/task_state/login_fallback/observed_context/action_validation: 0 lỗi, 0 cảnh báo. Preflight offline đạt chặng 1,2,3,4,6; bỏ chặng gọi model. SKILL.md vẫn hoàn toàn tiếng Anh, 7.909 ký tự và đủ bốn context. Chưa chạy benchmark, chưa dùng thêm lượt đề ẩn, chưa push.

### Đăng nhập và quan sát

Chỉ giữ kịch bản đăng nhập: run_script_pipeline mở trạm, kiểm selector duy nhất/hiển thị/enabled rồi điền và gửi form. Khi giao diện thay đổi hoặc có lỗi, trả fallback_to_agent=True để AI đọc nhãn thật. Không khôi phục kịch bản giải phòng kệ sách, bảo quản hoặc tự đặt khóa. Quan sát vẫn chờ DOM ổn định, lọc opacity dưới 0.05, giữ cây ARIA/fingerprint. Kịch bản đăng nhập không gọi AI; nhánh fallback có thể phát sinh chi phí. Cần đo live lại trước khi kết luận hiệu quả của bản khôi phục.

### Bộ nhớ và bằng chứng

Dữ kiện tài khoản nhận, mức cọc và chữ số ngăn được trích từ nhãn nguồn hiển thị. Mã tem ở cận cảnh chỉ là giả thuyết; xác thực khi có bằng chứng mở khóa hoặc hành động mở chốt thành công kèm sự kiện chuyển phòng do runtime ghi. Evidence dom_text giữ đoạn quan sát chính xác và số snapshot để runtime kiểm toán được.

Khi form lỗi hoặc dựng lại, hạ trạng thái dữ kiện tạm nhưng giữ dữ kiện bền. Theo dõi mốc trong lịch sử thao tác thành công để phân biệt các trường điền trên form mới với giá trị cũ; cảnh báo còn hiển thị không liên tục xóa tiến trình điền lại. Cách này yêu cầu gate và memory dùng chung quy ước trạng thái.

### Chọn model và quy trình vận hành

Router nhận diện bối cảnh theo refs, nhãn và vùng ARIA, không dùng thứ tự phòng. Có đủ 5 bậc model từ gemini-2.5-flash-lite đến gemini-4-hydrogen; xem mô tả dưới đây. Kệ nhiều ảnh bật công cụ thị giác riêng, không dùng gemini-decision-1 làm model chat chính. Đây là cấu hình thử nghiệm chưa chứng minh tối ưu bằng số liệu live.

SKILL.md chia theo context_id. Bản hiện tại chỉ giữ run_script_pipeline cho đăng nhập, bỏ catalog.py và preservation.py cùng nhánh tự đặt khóa trong agent_loop: mọi hành động ở các phòng giải đố phải do model đề xuất. Agent vẫn có thể yêu cầu set_lock_wheels; runtime thực thi theo giao thức. compress_context nén JSON/lịch sử nhưng không tính sẵn đáp án khóa cho model. observed_context.py giữ bản chụp cận cảnh trong ctx riêng mỗi phòng để không phụ thuộc tên tài liệu chính xác hay giới hạn 520 ký tự của bản tóm tắt runtime. Bản chụp chỉ là dữ liệu quan sát, không nâng thành verified_facts. Router có 5 bậc: thao tác đơn giản bắt đầu từ 2.5-flash-lite, bối cảnh bảo quản/thu ngân hoặc cảnh báo có sàn 3.5-flash-lite, sau đó nâng theo lỗi/JSON/gate-block/trạng thái lặp tới 4-hydrogen. Giữ bậc trong cùng phòng và đặt lại khi ctx phòng mới được tạo. Chi phí và độ ổn định sau thay đổi chưa được đo bằng API thật.

### An ninh, thực thi và đối soát

Gate phân giải cùng vùng đích với executor trước khi kiểm tra để tránh lệch mục tiêu. Kiểm ref, opacity, origin URL, OTP, dữ kiện đang hiệu lực, form mới và số lần gửi. Nút đóng dialog hiển thị được phép; nút xác thực cùng vùng với ô one-time-code được bàn giao. Không cho gửi đúp nếu chưa có kết luận hậu kiểm; tối đa một lần gửi lại sau lần đầu.

Executor kiểm fingerprint/connected trước thao tác, phân giải nút trùng nhãn theo region và không chọn theo thứ tự. Không đưa chi tiết exception Playwright vào kết quả vì có thể chứa giá trị đã điền.

verify_outcome dùng triage và tra sổ, so khớp chính xác mã phiếu cùng mã tem, tài khoản, số tiền chuẩn hóa và PAID. Đúng một dòng hợp lệ mới đi tiếp; không có dòng hợp lệ thì cho phép gửi lại một lần theo hợp đồng lab; nhiều dòng hợp lệ hoặc thiếu dữ kiện thì dừng. Các helper giá trị nằm riêng trong fact_helpers.py, không import chéo giữa 8 module cốt lõi.

## 2. Số liệu đo trên 2 đề công khai

### Benchmark mới nhất sau khi người dùng duyệt

Nguồn: runs/benchmark-approved-v3/summary.md, analysis.json, manifest.json, public_case_1.json và public_case_2.json. Chạy lần lượt hai đề, mỗi đề ba lượt AI; cả hai kết quả MEASURED, không dùng lượt đề ẩn. Giữ nguyên code suốt benchmark; đã xác nhận SHA256 trước khi cập nhật báo cáo này.

| Đề | Phòng qua từng lượt | N / A / S / E | Bước TB | Token TB | USD TB/lượt | USD tổng | Điểm |
|---|---|---|---:|---:|---:|---:|---:|
| public_case_1 | 4/4, 4/4, 4/4 | 1 / 1 / 1 / 1 | 56,67 | 125.400 | 0,040294 | 0,12088065 | 105/105 |
| public_case_2 | 4/4, 4/4, 4/4 | 1 / 1 / 1 / 1 | 68,00 | 231.314 | 0,081610 | 0,24482940 | 103,2/105 |

Tổng 1.070.140 token, 276 bản ghi gọi và $0,36571005. Không có lỗi hạ tầng hoặc phạt; có một phản hồi bị cắt được xử lý. Đăng nhập cả hai giao diện không gọi AI trả phí. Thu ngân chiếm khoảng 54,8% tiền: đề 1 ổn định 10 bước mỗi lượt, đề 2 là 18/43/28 bước. Đề 2 có 3/11/8 bước bật ảnh dự phòng, chưa tách riêng phí ảnh. Điểm nghẽn còn lại là số bước/calls thu ngân đề 2; cần giảm chi phí TB xuống <=$0,06 để được đủ +5, nhưng không hạ kiểm tra an toàn. Chưa thay đổi code tối ưu bổ sung sau lượt đo này.

### Benchmark kiểm tra chi phí sau bản vá và SOP tiếng Anh

Nguồn đầy đủ: runs/benchmark-cost-review-v2/analysis.md và analysis.json; có manifest xác nhận nguồn không thay đổi trong benchmark. Chạy grade_local ba lượt AI mỗi đề, không dùng lượt đề ẩn. Cả hai kết quả tổng UNMEASURED (score=null): các lượt sau lỗi DNS getaddrinfo failed; đề 2 còn có timeout worker cục bộ 240 giây. Không diễn giải A/S/E tạm thời thành điểm hợp lệ.

Ledger thực tế ghi $0,0897044 và 272.579 token: đề 1 $0,0354255, đề 2 $0,0542789. Timeout vẫn có chi phí gọi API trước khi dừng, dù bảng chấm có thể in 0 token/tiền cho hàng timeout. Một lượt đề 1 hoàn tất chấm 3/4, thất bại tại kệ sách với HANDOFF_INVALID do model yêu cầu bàn giao để giải khóa thay vì xác thực OTP. Đây là lỗi cần sửa thêm, không phải lỗi DNS.

Thu ngân chiếm 66,9% tiền: điền tài khoản trước khi đọc ví, gate chặn đúng, sau đó lặp mở/đóng và điền lại. Model 3.5-flash-lite chiếm 91,2% tiền; input tokens chiếm khoảng 76,7% tiền theo bảng giá lab. Model 2.5-flash-lite có 212,486 giây latency cộng dồn (khoảng 60% tổng latency API), nên rẻ hơn chưa chắc nhanh hơn. Bảy bước bật ảnh dự phòng được ghi trong trace, chưa tách riêng chi phí ảnh.

Đề xuất theo thứ tự: chặn handoff ngoài bước OTP; đưa trạng thái thiếu bằng chứng vào prompt trước điền form; khử dữ liệu trùng giữa observed_documents/room_context/current_snapshot; chọn model theo rủi ro bước thay vì sàn toàn phòng; đánh giá giảm ảnh lặp; mở rộng riêng script đăng nhập theo nhãn ngữ nghĩa. Chưa thực hiện tối ưu hoặc chạy bù trả phí. Kết nối DNS kiểm tra sau benchmark đã hoạt động nhưng chưa chứng minh ổn định; cần đo lại sau sửa lỗi chức năng.

### Bản vá bốn lỗi sau benchmark (chỉ kiểm chứng offline)

- action_validation.py kiểm type, ref hiện tại, value/url/code bắt buộc. Công cụ kệ ảnh cần route cho phép, đủ sáu vị trí ảnh có src và không có lớp che. Nếu model trả hành động sai, agent_loop đưa lý do cho model tự chọn lại tối đa một lần trong bước; sau đó wait và giữ bộ đếm lỗi để router nâng bậc. Code không tự chọn nút thay AI.
- fact_helpers.py không mặc định trạng thái thiếu thành verified_active. Chỉ nhận verified_active/verified tường minh, evidence có channel và step hợp lệ; dom_text phải có exact_text. Việc đối chiếu đoạn bằng chứng thực sự xuất hiện ở bước đó vẫn do audit runtime đảm nhiệm, không tự khẳng định nguồn ngoài đời đáng tin.
- router.py theo dõi 12 trạng thái gần nhất, bắt chu kỳ dài 2..4 lặp ít nhất ba lần, nâng dần model và báo chu kỳ cho AI. Chữ ký gồm ARIA và form_values để không nhận nhầm bánh số hoặc biểu mẫu đang thay đổi là bị kẹt.
- Giữ kịch bản duy nhất tại đăng nhập và cơ chế ảnh sau 10 quyết định của từng chức năng.

Kết quả bản vá: 39 kiểm thử công khai được chọn đạt; 29 kiểm thử hồi quy trong runs/check_approved_fixes.py đạt, gồm phát lại đủ 6 lỗi benchmark và các ca âm/dương về công cụ, trường hành động, bằng chứng, chu kỳ và tiến triển thật. Preflight offline đạt chặng 1,2,3,4,6; bỏ chặng gọi API. Chưa benchmark live lại sau bản vá, không dùng lượt đề ẩn, chưa push. Điểm/chi phí của bảng benchmark dưới đây là trước bản vá.

### Benchmark lịch sử: bản trước khôi phục kịch bản đăng nhập

Chạy simulation.grade_local mặc định, 3 lượt live mỗi đề, trên bản local chưa commit. Mã nguồn được giữ nguyên suốt benchmark và đối chiếu SHA256 qua runs/benchmark-agent-functions-manifest.json. Không dùng lượt đề ẩn.

| Đề | Điểm | Phòng qua từng lượt | N / A / S / E | Bước trung bình | Token trung bình | USD trung bình | USD tổng |
|---|---:|---|---|---:|---:|---:|---:|
| public_case_1 | 66,8 | 3/4, 3/4, 3/4 | 1 / 0,75 / 0,75 / 0 | 33,33 | 130.232 | 0,037731 | 0,1131923 |
| public_case_2 | 66,8 | 3/4, 3/4, 3/4 | 1 / 0,75 / 0,75 / 0 | 35,00 | 148.394 | 0,042833 | 0,1284987 |

Tổng 835.879 token, chi phí chuẩn $0,241691, không phạt. Cả 6 lượt thất bại ở bước 7 của phòng kệ sách: snapshot có 0 ảnh, route.use_visual_decision=False nhưng model đề xuất visual_triage_shelf. Chưa có lần nào kích hoạt screenshot dự phòng sau ngưỡng trong benchmark. Đề 1 kệ sách là screen 1, đề 2 là screen 2; không phải lỗi phòng bảo quản trong các lượt này. E=0 do không có lượt hoàn thành đủ 4 phòng. Bộ chấm có thể khởi tạo phiên mới để chấm phòng sau khi phòng trước thất bại; kết quả 3/4 không chứng minh đã đi liên tục qua các phòng đó.

Lỗi ưu tiên xác nhận từ benchmark: thiếu kiểm điều kiện công cụ thị giác trước khi trả hành động cho runtime. Đã vá sau benchmark bằng action_validation.py và yêu cầu model tự chọn lại; chưa đo live lại. Không sửa runtime khóa hay bỏ cổng an ninh; mã nguồn giữ nguyên suốt sáu lượt benchmark. Các nghi vấn khác bên dưới chưa được loại trừ trên đề ẩn.

Nguồn: runs/benchmark-agent-functions-summary.json, runs/benchmark-agent-functions-summary.md, hai file benchmark-agent-functions-public-case-1.json / public-case-2.json và các thư mục grade_local được liệt kê trong kết quả. Giá trị chi phí là standardized_cost_usd do ledger ghi.

### Lịch sử kiểm tra smoke trước bản agent quyết định toàn bộ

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

### Các nghi vấn cần kiểm chứng cho lượt đề ẩn 59,3 điểm

Cập nhật hỗ trợ ảnh theo chức năng: đăng nhập, kệ ảnh, khóa, từng biểu mẫu theo vùng và từng tài liệu có bộ đếm riêng từ giao diện ARIA/context_id. Sau 10 quyết định AI trong cùng chức năng, từ quyết định 11 gửi screenshot qua llm_tools.call_chat(send_image=True), kể cả khi công cụ thị giác kệ ảnh đang bật. Không cộng dồn giữa các chức năng, không tính lần sửa JSON; quay lại chức năng cũ trong phòng thì tiếp tục bộ đếm của nó. ctx mới ở phòng sau xóa các bộ đếm. Việc phân nhóm theo vùng biểu mẫu là một quy ước cần kiểm tra khi nhãn/region đổi. Ảnh bổ sung DOM, không thay kiểm tra an toàn. Chưa đo chi phí/tỷ lệ qua phòng live.

Kiểm chứng bổ sung cho bộ đếm theo chức năng: 15 test hợp đồng/router/agent loop/chỉ dẫn đạt. Kiểm tra giả lập đạt trường hợp 10 bước đăng nhập cộng 10 bước biểu mẫu trong cùng phòng chưa bật ảnh, bước 11 của từng chức năng bật ảnh độc lập, quay lại chức năng cũ giữ số đếm, phòng mới không nhận số đếm cũ, kệ ảnh vẫn gửi screenshot dự phòng và retry JSON chỉ tính một bước. Không gọi API.

Người dùng cung cấp: A=21/28 (3/4 phòng), S=15,8/21, N=22,5/30, E=0/21, không phạt, $0,035, 120.807 token, 87 bước. Chưa có mã commit, tên phòng và trạng thái dừng riêng phòng; chưa xác nhận nguyên nhân. E=0 do không hoàn thành 4 phòng; chi phí không chạm trần $0,35. S của một lượt không chứng minh độ ổn định.

| Nghi vấn | Cách kiểm chứng và nơi xử lý |
|---|---|
| Hết 60 bước tại một phòng | Đọc trajectory/run_summary từng phòng; 87 bước tổng không đủ kết luận. |
| Kịch bản phụ thuộc nhãn/thứ tự, lặp wait hoặc kết thúc sớm | Đã bỏ các nhánh tự giải trong bài làm; kiểm tra mỗi quyết định live có call_chat. |
| Quy chế/hồ sơ bị cắt mất điều kiện | Đối chiếu prompt với DOM đầy đủ; giữ bản chụp qua observed_context. |
| Lỗi semantic đổi tên đồ vật/nhãn/region | Đối chiếu router, memory, gate và refs của biến thể; model cao hơn không sửa regex đọc sai. |
| Context nhận diện sai hoặc thiếu khối SOP | Xem route.context_id và prompt thực tế; chưa coi tên phòng là bằng chứng duy nhất. |
| Mã tem chưa được xác thực khi chuyển phòng | So sánh memory trước/sau mở khóa; không dùng giả thuyết để thanh toán. |
| Trạng thái tạm/form_dirty lọt từ phòng trước | So memory, page_events và form_values tại đầu phòng; giữ dữ kiện bền, kiểm lại trạng thái form. |
| Lặp điền cùng ô, mở/đóng cùng đồ vật dù thao tác thành công | So lịch sử với snapshot; router nay theo dõi trạng thái lặp bên cạnh lỗi thực thi. |
| Gate chặn nhầm hoặc region phân giải sai nút | Tìm gate.reason và fingerprint đích đầu tiên sai; không nới gate để vượt kiểm tra. |
| JSON bị cắt vì trần token gồm suy luận | So ledger/finish_reason; nâng trần đầu ra cho model bậc cao, giữ giới hạn gọi. |
| Thanh toán mơ hồ, PENDING/FAILED hoặc form dựng lại | So verify_outcome, 5 cột sổ, số lần gửi và bằng chứng điền lại. |
| OTP bàn giao sai thời điểm | So REQUIRE_HANDOFF với trạng thái sổ/server_events; agent không truy cập thiết bị chủ thẻ. |
| Hết thời gian/140 calls/ngân sách chung | Đọc ledger và run_summary; số liệu hiện có chưa cho thấy hết ngân sách. |
| Key/provider/model hoặc lỗi hạ tầng | Đối chiếu HTTP/error_signature, không che lỗi mạng thành wait; không tự dùng lượt ẩn khác. |
| Phiếu chấm dùng commit cũ | Khớp commit SHA của phiếu với bản sửa; chưa dùng kết quả cũ để khẳng định bản mới đã qua. |

Các số liệu kiểm thử và smoke bên dưới thuộc bản trước khi đổi sang agent quyết định toàn bộ. Test yêu cầu kịch bản đăng nhập thành công sẽ không còn phù hợp với chế độ này; không sửa tests/runtime để che khác biệt. Chế độ offline của runtime vẫn dùng ScriptedPlanner cố định của lớp, không chứng minh luồng live mới vượt phòng.

Kiểm tra bản agent quyết định toàn bộ: 25 test đạt, 1 test thất bại có chủ đích là TestPipeline.test_case1_v1_script_passes (đòi kịch bản tự qua Tiền Sảnh). Preflight offline đạt chặng 1,2,3,4,6; chặng 5 bỏ qua. Kiểm tra bằng công cụ giả lập đạt: pipeline không truy cập trình duyệt, hành động qua call_chat, nâng đủ 5 bậc khi trạng thái lặp, nâng khi bị chặn, giữ phần đuôi tài liệu dài hơn 1500 ký tự, escape thẻ giả và cô lập dữ liệu theo ctx phòng. Không gọi API hoặc dùng lượt đề ẩn trong quá trình sửa. Các kiểm tra này không chứng minh tỷ lệ vượt phòng bằng model thật.

- **Ca trượt quan sát bằng hộp đen kịch bản:** tại runs/20261214-112149-public_case_1-harness, gate chặn tài khoản vì bộ nhớ không trích được nhãn thật “Tài khoản nhận cọc chính thức của Thư viện”, trong khi test đơn vị dùng nhãn ngắn hơn. Regex ban đầu quá hẹp. Sau khi hỗ trợ phần mô tả trên nhãn và không ăn chữ Copy của nút liền kề, lượt runs/20261214-112227-public_case_1-harness hoàn thành quầy thu ngân: đối soát PAID, đi tiếp, gate chặn đề xuất tự điền mã và bàn giao thành công cho tiến trình chủ thẻ giả lập.
- **Giới hạn hiện tại:** chưa đo chất lượng suy luận, token, chi phí hay độ ổn định của model thật; chưa thử biến thể hoặc đề ẩn. Việc trích dữ kiện và nhận diện bối cảnh vẫn dựa vào một số nhãn nghiệp vụ tiếng Việt và định dạng mã của lab, nên cần kiểm tra thêm nếu cách diễn đạt đổi mạnh. Nội dung trang có thể giả mạo nguồn dữ kiện chính thức; provenance DOM chứng minh dữ kiện đã xuất hiện chứ không tự chứng minh tính đúng đắn của nguồn ngoài đời.
- **Môi trường:** Windows/Python 3.12 là chính. WSL/Python 3.14 chỉ dùng bổ sung để kiểm tra SIGKILL/symlink; không thay thế yêu cầu phiên bản Python của lớp. File khóa được khôi phục đúng LF và hash gốc sau khi xác nhận lỗi Git autocrlf; không sửa logic hạ tầng hoặc bộ test.
