# Lịch sử làm việc và chạy agent — Lab Day 27

File ghi chú cục bộ trong `runs/`, được Git bỏ qua và không thuộc bộ bài nộp.
Ngày giờ ghi theo múi giờ Việt Nam (Asia/Saigon).
Không ghi API key, mật khẩu, OTP hoặc thông tin bí mật vào nhật ký.

## Trạng thái hiện tại

- Đã đọc hướng dẫn, luật, thang điểm, 8 module khởi đầu, kiểu dữ liệu và các kiểm tra liên quan.
- Đã hoàn thiện pipeline, perception, memory, router, security_gate, browser_tools và helper kiểm dữ kiện; viết SOP và báo cáo.
- Theo lựa chọn của người dùng, giữ compress_context và agent_loop ở bản nền đến khi có số liệu live và điểm nền an toàn.
- Đã chạy baseline miễn phí trên hai đề: mỗi đề 1/4 phòng, 0/5 cặp A–D.
- Bản hiện tại chạy scripted-only-smoke: cả hai đề 4/4 phòng và 5/5 cặp A–D, N=1,00.
- Kiểm tra hợp đồng và chỉ dẫn: 38/38 đạt trên Windows/Python 3.12.10; preflight offline đạt các chặng 1, 2, 3, 4, 6 (bỏ qua ping model chặng 5).
- Kết quả cuối Windows: 238 test đạt qua 19 module chạy riêng tiến trình, bỏ chọn 4 test SIGKILL/symlink; hợp đồng cuối 32/32 đạt sau sửa animation. Bốn test bỏ chọn đạt trong lượt WSL bổ sung.
- Đã được người dùng cho phép ping AI ở chặng 5: gemini-2.5-flash-lite thành công, chi phí $0.000005; preflight đầy đủ đạt 6/6, exit code 0, SẴN SÀNG NỘP.
- Chưa chạy trò chơi bằng model thật, chưa đo token/chi phí/độ ổn định live toàn lượt, chưa thử đề ẩn. Người dùng đã yêu cầu đồng bộ code và history lên origin/main của đội 2SS.
- Chưa xác nhận hai đề công khai pass full bằng model thật. Kết quả 4/4 hiện có là kịch bản miễn phí, không phải kết quả live.
- Chạy API thật trên máy với hai đề công khai chỉ dùng hạn mức key cá nhân, không trừ 5 lượt thử đề ẩn. Ping chặng 5 cũng không trừ lượt đề ẩn.
- Chỉ thao tác Chạy thử đề ẩn trên cổng nộp bài mới dùng lượt trong hạn mức 5 lần của đội. Hiện chưa dùng lượt nào; người dùng giới hạn chỉ chạy 1 lượt sau khi xác nhận.
- Giới hạn mới của người dùng: chỉ dùng đúng 1 lượt thử đề ẩn để lấy điểm; phải hỏi trước khi chạy, không tự chạy lại khi lỗi hoặc điểm thấp.
- Cách gọi màn: 3 màn giải đố thực tế (kệ sách, bảo quản, thu ngân) cộng Tiền Sảnh đăng nhập; máy chấm tính tổng 4 phòng.
- Tài liệu lớp hiện yêu cầu 3 thành viên; cần xác nhận với giảng viên về đội 2 người.

## Nhật ký công việc

| Ngày | Công việc | Kết quả / quyết định |
|---|---|---|
| 2026-12-14 | Khảo sát workspace và trạng thái Git | Repo là bản khởi đầu, tại thời điểm khảo sát chưa có thay đổi Git |
| 2026-12-14 | Đọc README, RULES, RUBRIC, TEAM, SKILL và REPORT | Xác định phạm vi sửa, yêu cầu 9 hàm, giới hạn và cách chấm |
| 2026-12-14 | Đọc 8 module, kiểu dữ liệu, mẫu kiến trúc và kiểm tra liên quan | Xác định phần còn thiếu: quan sát ổn định, bộ nhớ xác thực, router thị giác, gate, thực thi và đối soát |
| 2026-12-14 | Chia việc cho 2 người | Người 1 phụ trách quan sát, bộ nhớ và suy luận; người 2 phụ trách đăng nhập, an toàn và thực thi |
| 2026-12-14 | Tạo nhật ký này | Dùng để cập nhật các thay đổi và kết quả chạy thực tế về sau |
| 2026-12-14 | Pull `origin/main` bằng fast-forward | Cập nhật từ `fd439e4` lên `eaf07be`; nhận thông tin đội 2SS và email, mã học viên của hai thành viên |
| 2026-12-14 | Ghi phân công vào `TEAM.md` | Thành viên 1 (toanhq) phụ trách quan sát, bộ nhớ và suy luận; thành viên 2 (truongtx2) phụ trách đăng nhập, an toàn, thực thi và tích hợp |
| 2026-12-14 | Chốt phạm vi với người dùng | Chỉ chạy miễn phí; theo thứ tự README; giữ script gọn và hai module tối ưu ở bản nền; model thật phải hỏi lại |
| 2026-12-14 | Chuẩn bị môi trường | Tạo .venv bằng Python 3.12.10 có sẵn; cài pytest 9.2.0, Playwright 1.66.0 và Chromium trong runs/pw-browsers |
| 2026-12-14 | Kiểm tra ranh giới baseline | StaticBoundarySelfCheck: 6 đạt |
| 2026-12-14 | Chạy baseline toàn bộ test | 215 đạt, 27 lỗi; gồm lỗi harness, Windows SIGKILL/symlink/encoding và test quét nhầm thư viện .venv |
| 2026-12-14 | Mốc 1: đăng nhập | Script kiểm selector, hiển thị, enabled và fallback an toàn; 2/2 test Pipeline đạt |
| 2026-12-14 | Mốc 2: quan sát, bộ nhớ, thực thi | 11/11 test Memory, Perception, BrowserTools đạt |
| 2026-12-14 | Mốc 3: router và SOP | Chọn model theo giao diện/rủi ro; bật thị giác kệ ảnh; SOP gồm 4 context, 5571 ký tự |
| 2026-12-14 | Mốc 4: an toàn và đối soát | Đủ 5 trạm gate; chống stale/ambiguous; đối soát đủ 5 cột; xử lý form dựng lại và bàn giao chủ thẻ |
| 2026-12-14 | Đọc hộp đen và sửa lỗi tích hợp | Nhãn tài khoản thật dài hơn fixture và có chữ Copy liền kề; sửa trích dữ kiện, quầy thu ngân chuyển từ AGENT_GAVE_UP sang COMPLETED |
| 2026-12-14 | Kiểm tra hợp đồng + chỉ dẫn | 38/38 đạt; sau tăng cường chống field giả mạo, 16/16 kiểm tra liên quan đạt |
| 2026-12-14 | Khôi phục hash file khóa theo phê duyệt | 69 file chỉ lệch CRLF; khôi phục LF, đặt core.autocrlf=false riêng repo; khớp 230/230 hash gốc |
| 2026-12-14 | Hoàn thiện REPORT.md | Ghi số liệu smoke, thiết kế, lỗi thực tế và giới hạn; không bịa số liệu live |
| 2026-12-14 | Kiểm tra preflight offline | Đạt chặng 1, 2, 3, 4, 6; chặng 5 bỏ qua, chưa ping AI |
| 2026-12-14 | Kiểm tra WSL bổ sung theo phê duyệt | Ubuntu chỉ có Python 3.14, tạo môi trường trong runs; 234 test đạt, 8 lỗi trình duyệt do thiếu libnspr4.so; các lỗi SIGKILL/symlink của Windows không xuất hiện |
| 2026-12-14 | Chốt giới hạn lượt chạy với người dùng | Chỉ thử đề ẩn 1 lần, không dùng hết 5 lượt; chưa có lượt nào được sử dụng |
| 2026-12-14 | Phân biệt số màn | 3 màn giải đố, cộng đăng nhập thành 4 phòng trong README và bộ chấm |
| 2026-12-14 | Sửa lỗi animation ở lần khởi động lạnh | Kích hoạt button đã kiểm tra bằng Enter chuẩn; đăng nhập lặp 10/10 phiên đạt, chậm nhất 0,288 giây |
| 2026-12-14 | Chốt kiểm tra Windows | 238 test đạt qua 19 module riêng tiến trình; 4 test SIGKILL/symlink bỏ chọn và đã đạt trên WSL; không sửa bộ test |
| 2026-12-14 | Kiểm tra hợp đồng cuối | test_public_contract.py: 32/32 đạt trong 80,51 giây sau sửa animation; log test_public_contract-windows-final.log |
| 2026-12-14 | Cập nhật báo cáo tiến độ theo yêu cầu | REPORT.md và history ghi đủ kết quả offline, giới hạn môi trường, 3 màn giải đố cộng đăng nhập và giới hạn chỉ thử đề ẩn 1 lần |
| 2026-12-14 | Kiểm tra bật nhận diện hình ảnh theo yêu cầu | Router hiện đã bật use_visual_decision=True và send_image=True cho kệ nhiều ảnh; 2/2 test Router đạt. Vòng chat không gửi ảnh trùng khi dùng công cụ thị giác riêng; chưa gọi model thật |
| 2026-12-14 | Hoàn thành chặng 5 theo yêu cầu người dùng | Ping gemini-2.5-flash-lite thành công, cost=$0.000005; preflight PASS 6/6, exit code 0. Lượt đầu bị sandbox chặn mạng, lần thực thi được cấp quyền mạng thành công; không chạy đề ẩn |
| 2026-12-14 | Làm rõ kết quả chạy thật | Chưa chạy hai đề công khai bằng model thật, chưa có kết luận live pass full; kết quả hiện tại là kịch bản miễn phí và một ping API thành công |
| 2026-12-14 | Làm rõ chi phí API và lượt đề ẩn | Chạy live đề công khai trên máy dùng key cá nhân, không trừ lượt đề ẩn; chỉ bấm Chạy thử đề ẩn trên cổng mới dùng lượt. Chưa có yêu cầu cho phép chạy live hai đề trong trao đổi này |
| 2026-12-14 | Chốt phạm vi commit/push theo yêu cầu | Đích origin/main của hoquoctoan1/K5-Track3-Day27-Browser-Use-Agent-2S, không phải upstream của lớp. Đồng bộ TEAM.md, code/SOP/báo cáo trong harness và duy nhất runs/AGENT_HISTORY.md; không đưa .env, log, môi trường hoặc bản sao kiểm tra lên repo. Fetch xác nhận main đang khớp origin/main trước khi commit |

## Báo cáo tiến độ theo Bước 5 README

| Mốc | Trạng thái | Bằng chứng |
|---|---|---|
| Môi trường | Xong phần miễn phí | Windows Python 3.12.10 + Playwright + Chromium; WSL Python 3.14 chỉ bổ sung |
| Mốc 0 — Baseline | Xong baseline kịch bản; baseline live chưa chạy | Hai đề đều 1/4 phòng, 0/5 cặp A–D trước sửa |
| Mốc 1 — Tiền Sảnh | Xong | Script tĩnh, fallback khi UI đổi; kiểm tra lặp 10/10, chậm nhất 0,288 giây |
| Mốc 2 — Quan sát, bộ nhớ, thực thi | Xong kiểm tra miễn phí | Chờ DOM, lọc nút ẩn, xác thực mã tem, hạ trạng thái form, chống stale/ambiguous |
| Mốc 3 — Router và SOP | Xong bản nền đã nâng cấp | Router theo ARIA/rủi ro, thị giác kệ ảnh; SOP 5571/8000 ký tự |
| Mốc 4 — Gate, đối soát, báo cáo | Xong phần offline | Đủ 9 hàm; hai đề 4/4 phòng, 5/5 cặp; preflight offline đạt |
| Tối ưu sâu | Chưa thực hiện theo lựa chọn người dùng | compress_context và agent_loop giữ bản nền; chờ số liệu live và điểm nền an toàn |
| Chặng 5 — kiểm tra key | Xong | Ping gemini-2.5-flash-lite thành công, $0.000005; preflight đủ 6/6 chặng |
| Chạy trò chơi bằng model thật, lấy điểm | Chưa chạy | Chưa dùng lượt đề ẩn; phải xin phép trước, giới hạn chỉ 1 lượt |
| Commit/push | Đã được người dùng yêu cầu | Đồng bộ origin/main; trong runs chỉ đưa AGENT_HISTORY.md vào commit |
| Nộp / thử đề ẩn | Chưa thực hiện | Không tự thao tác cổng nộp bài; chỉ 1 lượt thử sau khi người dùng xác nhận |

## Phân công đã đề xuất

| Người | File sở hữu | Trách nhiệm bổ sung |
|---|---|---|
| Người 1 | `perception.py`, `memory.py`, `router.py`, `compress_context.py`, `agent_loop.py` | Chủ trì `harness/SKILL.md`, tổng hợp số liệu báo cáo |
| Người 2 | `script_pipeline.py`, `security_gate.py`, `browser_tools.py` | Tích hợp `adapters.py`, bổ sung SOP an toàn, kiểm tra bản nộp |

Hai người cần chốt khóa bộ nhớ, trạng thái xác thực, điều kiện điền lại form và `context_id` trước khi tích hợp.

## Lịch sử chạy thực nghiệm

Các lượt dưới đây đều miễn phí. Dùng N/A cho các chỉ số model thật chưa đo.

| ID | Thời gian | Người chạy | Commit / phiên bản | Lệnh / chế độ | Đề | Kết quả | Phòng qua | Token | Chi phí USD | Log |
|---|---|---|---|---|---|---|---|---|---|---|
| BASE-01 | 2026-12-14 | Agent | Trước sửa harness | grade_local --scripted-only-smoke | public_case_1 | 0/5 cặp A–D | 1/4 | N/A | 0 (offline) | baseline-public-case-1.log / .json |
| BASE-02 | 2026-12-14 | Agent | Trước sửa harness | grade_local --scripted-only-smoke | public_case_2 | 0/5 cặp A–D | 1/4 | N/A | 0 (offline) | baseline-public-case-2.log / .json |
| IMPL-01 | 2026-12-14 | Agent | Năng lực nền đã hoàn thiện | grade_local --scripted-only-smoke | public_case_1 | 5/5 cặp A–D, N=1,00 | 4/4 | N/A | 0 (offline) | implemented-public-case-1.log / .json |
| IMPL-02 | 2026-12-14 | Agent | Năng lực nền đã hoàn thiện | grade_local --scripted-only-smoke | public_case_2 | 5/5 cặp A–D, N=1,00 | 4/4 | N/A | 0 (offline) | implemented-public-case-2.log / .json |

Phân biệt rõ chế độ offline/mock và model thật. Không dùng số liệu mock làm số liệu model thật.

## Mẫu ghi chi tiết một lượt chạy

```markdown
### RUN-001 — <ngày giờ Việt Nam>

- Người chạy:
- Commit / phiên bản:
- Mục tiêu kiểm tra:
- Thay đổi trước lượt chạy:
- Lệnh đã chạy:
- Đề và chế độ (offline/mock/live):
- Kết quả thực tế / exit code:
- Phòng qua, số bước:
- Token và chi phí (nếu có):
- N / A / S / E và điểm (nếu có từ grade_local):
- Thư mục log / lỗi quan sát được:
- Nguyên nhân đã xác nhận hoặc giả thuyết cần kiểm tra:
- Việc tiếp theo:
```

## Các bước kiểm tra tiếp theo

1. Tổng hợp kết quả toàn bộ test Windows và lựa chọn xử lý thư viện Linux còn thiếu.
2. Ping AI đã được phê duyệt và hoàn thành. Hỏi người dùng trước khi chạy trò chơi bằng model thật hoặc dùng 1 lượt thử đề ẩn. Không coi smoke hay ping là kết quả giải trò chơi live.
3. Khi được phép, đo bằng grade_local trên hai đề, đọc hộp đen và cập nhật REPORT.md.
4. Chỉ tối ưu sâu compress_context/agent_loop sau số liệu live; thử đề ẩn và nộp theo quy trình đã được người dùng chấp thuận.

## Lệnh môi trường Windows

Chromium được cài trong workspace. Trong PowerShell ở gốc repo, đặt biến trước khi chạy:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) 'runs/pw-browsers'
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m simulation.preflight_check --offline
```

Các bản sao runs/windows-checkout và runs/linux-checkout chỉ chứa nguồn bài làm cùng file theo dõi Git, không chứa .env/virtualenv. Nguồn được kiểm tra hash khi sao chép nhằm tránh test vệ sinh quét nhầm .venv. Windows/Python 3.12 là môi trường chính, WSL/Python 3.14 là kiểm tra bổ sung.
