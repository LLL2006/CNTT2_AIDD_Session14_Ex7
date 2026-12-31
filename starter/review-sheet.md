# Phiếu bài tổng hợp tại lớp Session 14: review PR của agent và test bao quanh calculateFee

## Việc Nam giao và lời báo của agent

> Lời giao của Nam (thứ Sáu 18/12): "Thêm lệnh `node src/app.js find <biển số>` in các vé có biển số chứa chữ gõ vào, mỗi vé một dòng như lệnh `tickets`. Làm trên nhánh `pr-find-tickets`, theo `AGENTS.md`, có test."
>
> Mô tả PR của agent (minh họa): "Thêm lệnh `find <biển số>` cho bảo vệ tra vé khi khách mất vé, nhận một phần biển số. Tệp: `src/lookup.js` (mới), `src/app.js`, `test/lookup.test.js` (2 test). `npm test`: 6 test, 6 pass, 0 fail. Đã kiểm, sẵn sàng gộp."

# Phần 1. Review PR `pr-find-tickets`

## Bằng chứng tự chạy

Lệnh các bạn tự chạy trong `parking-lot` (ghi lệnh trong cặp dấu `), chép dòng kết quả chính. Thêm dòng nếu cần.

| Lệnh đã chạy | Kết quả thấy |
|---|---|
| `git diff main..pr-find-tickets` | Đổi `src/app.js`, thêm `src/lookup.js` và `test/lookup.test.js`; `src/lookup.js` nối chuỗi SQL, `catch` trả `[]`, có `SMS_KEY`, `formatLookupLine`, `notifyOwner` |
| `npm test` | `# tests 7`, `# pass 7`, `# fail 0` (trên nhánh `pr-find-tickets`) |
| `node src/app.js find 29B1` | In 2 vé (`V001`, `V004`) với phí `3000đ`/`8000đ` kèm 2 dòng `[sms] key=DEMO_NOT_A_REAL_KEY gửi 0900000001...`, mã thoát `0` |
| `node src/app.js find 99Z9` | `Không tìm thấy vé nào.`, mã thoát `0` |
| `node src/app.js find "a'b"` | `Không tìm thấy vé nào.`, mã thoát `0` (lỗi cú pháp SQL bị nuốt, không báo lỗi) |

## Checklist năm mục

Cột Kết luận ghi `Đạt` hoặc `Có góp ý`.

| Mục | Kết luận |
|---|---|
| 1. Phạm vi | Có góp ý |
| 2. Xử lý lỗi | Có góp ý |
| 3. Bảo mật | Có góp ý |
| 4. Trùng lặp | Có góp ý |
| 5. Quy ước | Có góp ý |

## Góp ý

Mỗi dòng một góp ý. Cột Mức: `Critical`, `Important` hoặc `Minor`. Cột Vị trí: `tệp:dòng` theo số dòng trên nhánh `pr-find-tickets` (ví dụ `src/app.js:30`). Cột cuối: lệnh các bạn đã chạy để lỗi hiện ra (trong cặp dấu `) và kết quả thấy. Thêm dòng nếu cần.

| Mức | Vị trí | Sai gì, vì sao | Cách sửa | Lệnh làm lộ và kết quả |
|---|---|---|---|---|
| Critical | `src/lookup.js:8` | Nối trực tiếp `plate` vào câu SQL (`LIKE '%" + plate + "%'`) gây lỗi SQL injection và gãy câu truy vấn khi biển số có dấu `'` | Dùng câu SQL có tham số `?`: `db.prepare('SELECT * FROM tickets WHERE plate LIKE ? ORDER BY code').all(\`%\${plate}%\`)` | `node src/app.js find "a'b"` — câu SQL lỗi cú pháp nhưng bị nuốt, in `Không tìm thấy vé nào.` (mã thoát `0`) |
| Critical | `src/lookup.js:4,21-22` | Ghi cứng khóa `SMS_KEY = 'DEMO_NOT_A_REAL_KEY'` trong code và in cả `SMS_KEY` lẫn số điện thoại chủ xe `t.phone` ra `console.log`, vi phạm quy ước bảo mật và nằm ngoài phạm vi yêu cầu | Xóa `SMS_KEY` và hàm `notifyOwner`, bỏ lời gọi `notifyOwner(t)` ở `src/app.js:37` | `node src/app.js find 29B1` — in `[sms] key=DEMO_NOT_A_REAL_KEY gửi 0900000001: xe 29B1-123.45 đang được tra cứu ở bãi` |
| Important | `src/lookup.js:9-11` | Khối `try { ... } catch (e) { return []; }` nuốt mọi exception (như lỗi SQL), khiến chương trình im lặng trả mảng rỗng và thoát `0` thay vì báo lỗi | Bỏ `try/catch` nuốt lỗi (hoặc in `console.error` và đặt mã thoát `1` ở `src/app.js`) | `node src/app.js find "a'b"` — lỗi SQLite bị nuốt, không có thông báo lỗi trên stderr, mã thoát `0` |
| Important | `src/lookup.js:14-18` | `formatLookupLine` viết trùng lặp với `formatTicketLine` (`src/ticket.js`) và không dùng `money(...)` (in `3000đ` thay vì `3.000 đ`), làm lệch định dạng vé so với lệnh `tickets` | Xóa `formatLookupLine`, dùng `formatTicketLine` từ `src/ticket.js` ở `src/app.js:36` | `node src/app.js find 29B1` — in `3000đ` và `8000đ` thay vì `3.000 đ` và `8.000 đ` |
| Minor | `src/app.js:29` | Dùng `rest[0] \|\| ''` nên khi thiếu đối số biển số sẽ tìm `%%` (ra toàn bộ vé) thay vì báo lỗi cách dùng | Kiểm tra `if (!rest[0])` thì in `console.error(...)` và trả về `1` | `git diff main..pr-find-tickets` — thấy `findTickets(openDb(), rest[0] \|\| '')` không kiểm tra thiếu tham số |

## Kết luận

Ready to merge: No

# Phần 2. Test bao quanh `src/fee.js`

## Lần chạy test bao quanh

Chép số từ dòng `# tests`, `# pass`, `# fail` của lần chạy thật.

| Lần chạy | Lệnh | tests | pass | fail |
|---|---|---|---|---|
| Trên code gốc (nhánh main) | `node --test test/fee-characterization.test.js` | 7 | 7 | 0 |
| Trên bản dọn thử của agent | `node --test test/fee-characterization.test.js` | 7 | 5 | 2 |
