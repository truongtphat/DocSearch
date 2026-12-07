# Hướng dẫn sử dụng DocSearch

DocSearch giúp bạn tìm chữ trong các tệp PDF, Word và Excel nằm trong những thư mục bạn chọn. Mọi việc chạy trên chính máy tính của bạn và không cần mạng. DocSearch không bao giờ thay đổi, di chuyển hay xóa tệp gốc.

Hướng dẫn này mở trong một cửa sổ của DocSearch. Để mở lại, bấm nút **?** ở góc trên bên phải cửa sổ chính.

Ảnh trong hướng dẫn chụp từ dữ liệu mẫu.

## 1. Cài đặt và lần chạy đầu

### Cài đặt chương trình

1. Chạy `DocSearch-Setup.exe`. Trình cài đặt cần Windows 10 hoặc 11 (64-bit). Không cần quyền quản trị viên, trừ một lần hỏi tùy chọn để thêm quy tắc tường lửa. Nếu bạn từ chối lần hỏi này, trang cuối sẽ báo rằng quy tắc chưa được thêm. DocSearch vẫn hoạt động bình thường.
2. Nếu máy chưa có SumatraPDF, trình cài đặt hiện trang *Recommended extra: SumatraPDF* (tiêu đề tiếng Anh vì trình cài đặt chỉ có tiếng Anh). Trang này đề nghị cài SumatraPDF, một trình xem PDF miễn phí, để kết quả PDF mở đúng trang có chữ cần tìm.
3. Giữ ô *Install SumatraPDF (free PDF viewer, about 10 MB)* được tick (nghĩa là: cài SumatraPDF, khoảng 10 MB) để kết quả PDF mở đúng trang.
4. Bỏ tick ô đó nếu không muốn cài. Khi đó DocSearch mở PDF ở trang 1 bằng trình xem PDF bạn thường dùng.
5. Không tải gì từ mạng. Bản SumatraPDF đã nằm sẵn trong trình cài đặt.
6. Nếu cài SumatraPDF bị lỗi, trang cuối sẽ báo điều đó. DocSearch vẫn hoạt động và mở PDF ở trang 1.

### Lần chạy đầu

Lần đầu mở DocSearch, cửa sổ **Thiết lập DocSearch** hiện ra.

1. Bấm **Thêm thư mục...** và chọn thư mục chứa tài liệu của bạn.
2. Lặp lại bước 1 để thêm các thư mục khác.
3. Chọn thư mục thêm nhầm rồi bấm **Bỏ thư mục**.
4. Bấm **Next >** để sang trang tiếp theo.
5. Trên trang cuối, bấm **Bắt đầu đọc**.

DocSearch đọc các thư mục ở chế độ nền. Bạn có thể tìm kiếm ngay trong lúc chương trình làm việc.

Muốn đổi thư mục sau này, bấm **Cài đặt** ở thanh trên cùng, rồi dùng mục **Thư mục cần tìm** với các nút **Thêm...** và **Bỏ**. Nút **Ngôn ngữ** ở thanh trên cùng đổi giữa tiếng Việt và tiếng Anh.

## 2. Tìm kiếm

![Ô tìm kiếm và các bộ lọc](img/gui/guide-search.png)

1. Chọn tab **Tìm kiếm** ở thanh trên cùng.
2. Gõ từ cần tìm vào ô có chữ gợi ý **Nhập từ cần tìm**.
3. Nhấn Enter hoặc bấm **Tìm**.

Các bộ lọc nằm dưới ô tìm kiếm. Khi bạn đổi bộ lọc, DocSearch tìm lại ngay với từ đang có.

- **PDF** và **Word**: chỉ tìm trong loại tệp được chọn. Nếu không chọn loại nào, DocSearch tìm trong mọi loại. Word gồm cả tệp .doc và .docx.
- **Thư mục**: bấm **Chọn...** để chỉ tìm trong một thư mục. Bấm **Xóa** để tìm trong mọi thư mục.
- **Từ** và **Đến**: chỉ tìm trong các tệp được sửa trong khoảng ngày này.
- **Cách tìm**:
  - **Thông thường**: không cần gõ đúng dấu tiếng Việt. Gõ "cong" vẫn tìm thấy "Công".
  - **Giữ nguyên dấu**: chỉ tìm đúng các dấu bạn đã gõ.
  - **Gồm lỗi OCR**: cũng tìm chữ bị đọc sai khi quét giấy.
- **Cho phép sai khác nhỏ về chính tả**: tick để tìm cả những từ gõ khác một chút. Kết quả có thể gồm cả từ gần giống.

## 3. Kết quả theo tệp

Kết quả hiện theo từng tệp. Mỗi dòng cho biết loại tệp (PDF, Word hoặc Excel), tên tệp, số kết quả, thư mục và các trang có chữ cần tìm, ví dụ "trang 1, 2, 3". Phía trên danh sách, dòng **Kết quả** cho biết số tệp và số trang tìm thấy.

1. Bấm vào mũi tên nhỏ ở bên phải một tệp để mở danh sách các trang của tệp đó.
2. Bấm vào một trang để xem trước trang đó (xem mục 4).
3. Bỏ tick **Gộp theo tệp** nếu muốn xem danh sách từng trang, không gộp theo tệp.

## 4. Xem trước

Khi chọn một kết quả, khung **Xem trước** hiện trang có chữ cần tìm. Các chữ tìm thấy được tô sáng.

1. Bấm **Kết quả kế tiếp** hoặc **Kết quả trước** để chuyển sang kết quả khác.
2. Dòng chữ phía trên khung cho biết bạn đang ở đâu, ví dụ "Trang 3 trên 12, kết quả 2 trên 5".
3. Giữ phím **Ctrl** và cuộn chuột để phóng to hoặc thu nhỏ trang.

Tệp Word được hiện đúng bố cục gốc, có bảng, hình và phông chữ như khi bạn mở bằng Word. Trong lúc chuẩn bị, khung hiện dòng **Đang chuẩn bị bản xem đúng định dạng…**. Lần đầu xem một tệp Word sẽ hơi lâu, vì Word phải khởi động. Các lần sau nhanh hơn, trừ khi tệp đã thay đổi.

Nếu Word không mở được tệp, khung chỉ hiện chữ của tệp, kèm dòng **Chỉ hiển thị văn bản – Word không mở được tệp này.**

## 5. Mở và thao tác

- Bấm đúp vào một kết quả để mở tệp tại đúng trang đó.
- Bấm chuột phải vào một kết quả để mở menu. Các lệnh trong menu:
  - **Mở tại trang**: mở tệp ở trang có kết quả.
  - **Hiện trong thư mục**: mở Windows Explorer và chọn tệp.
  - **Chép đường dẫn**: chép đường dẫn đầy đủ của tệp để dán vào nơi khác.
  - **Chép nội dung**: chép đoạn chữ đang hiện trong kết quả.
  - **In**: in tệp bằng chương trình in của Windows.
  - **Tạo bản có thể tìm kiếm**: với tệp scan, tạo một bản có chữ đọc được và hiện bản đó trong thư mục. Bản này được lưu trong thư mục dữ liệu của DocSearch. Tệp gốc không đổi.
- Để xuất kết quả ra Excel, tìm kiếm trước, rồi bấm **Xuất ra Excel...**. Chọn nơi lưu và tên tệp. Nếu tên đã có, hãy chọn tên khác.
- Dòng thông báo ngắn ở cuối cửa sổ cho biết thao tác đã xong, ví dụ **Đã chép đường dẫn**.

## 6. Tìm kiếm đã lưu

- Các từ bạn vừa tìm được ghi vào tab **Gần đây**, ở khung **Tìm kiếm** bên trái.
- Để giữ lại một tìm kiếm, gõ từ cần tìm rồi bấm **Lưu tìm kiếm**. Đặt tên cho nó, rồi xem trong tab **Đã lưu**.
- Bấm đúp vào một dòng (hoặc chọn dòng rồi nhấn Enter) để chạy lại tìm kiếm đó.
- Bấm chuột phải vào một dòng để **Đổi tên** hoặc **Xóa**. Xóa cần xác nhận và không thể hoàn tác.

## 7. Tổng quan và Hoạt động

**Tổng quan** cho biết tình hình chỉ mục:

![Trang Tổng quan](img/gui/guide-overview.png)

- Bốn ô màu ở đầu trang: **Tài liệu**, **Trang**, **Trang chờ đọc ảnh** và **Lỗi cần xem**.
- Ba biểu đồ: **Tài liệu theo loại**, **Tài liệu theo trạng thái** và **Lỗi theo nguyên nhân**.
- Bấm ô **Lỗi cần xem** để mở tab **Hoạt động** ở phần **Sự cố**.
- Nếu chưa có gì được lập chỉ mục, trang này hiện nút **Mở Cài đặt**.

**Hoạt động** cho biết DocSearch đang làm gì:

![Tab Hoạt động](img/gui/guide-activity.png)

- Phần **Công việc nền** cho biết DocSearch đang kiểm tra thư mục, đang đọc tệp nào và còn bao nhiêu trang chờ đọc.
- Tab **Hiện tại và lịch sử** có bảng các lần cập nhật gần đây, gồm số tệp mới, đã đổi, đã xóa và lỗi.
- Tab **Sự cố** liệt kê các tệp không đọc được và lý do. Bấm **Thử lại** cho một tệp, hoặc **Thử lại tất cả**. Dùng **Trước** và **Sau** để xem các trang danh sách.
- Ở thanh dưới cùng: **Cập nhật ngay** để kiểm tra tệp mới ngay, **Tạm dừng** để dừng việc đọc, **Bắt đầu** khi bộ lập chỉ mục đã dừng, và **Chi tiết** để mở tab **Hoạt động**.

## 8. Tệp scan

Tệp scan là tệp PDF chụp từ giấy, nên chữ trong đó không đọc trực tiếp được. DocSearch phải nhận dạng chữ trên từng trang (gọi là OCR). Việc này chạy nền và có thể mất một lúc.

- Tệp đang được đọc sẽ có trạng thái **Chưa đọc xong toàn bộ**. Kết quả có thể thiếu chữ ở các trang chưa đọc.
- Dòng chữ **Đang đọc tài liệu scan** ở thanh dưới cho biết số trang đã đọc và thời gian còn lại.
- Khi còn tệp chưa đọc xong, cửa sổ hiện dòng **Chỉ mục chưa đầy đủ**.
- Việc đọc tạm dừng khi bạn bấm **Tạm dừng**. Nó cũng có thể tự tạm dừng khi máy dùng pin hoặc đang bận, nếu bạn bật tùy chọn đó trong **Cài đặt**.
- Trong **Cài đặt**, mục **Tài liệu scan** có ba lựa chọn: chỉ lập chỉ mục (nhanh nhất), lập chỉ mục và giữ một bản sao tìm kiếm được, hoặc chỉ đọc trang scan khi bạn mở trang đó.

## 9. Khay hệ thống và Ctrl+Alt+F

- Khi bạn đóng cửa sổ, DocSearch không thoát. Nó thu nhỏ xuống khay hệ thống (góc dưới bên phải màn hình, gần đồng hồ) và tiếp tục làm việc.
- Bấm biểu tượng DocSearch ở khay để mở menu:
  - **Mở DocSearch**: hiện lại cửa sổ.
  - **Thoát**: đóng cửa sổ, việc đọc tài liệu vẫn tiếp tục.
  - **Thoát và dừng lập chỉ mục**: thoát và dừng việc đọc tài liệu.
- Nhấn **Ctrl+Alt+F** để mở cửa sổ và đưa con trỏ vào ô tìm kiếm. Nếu tổ hợp phím này đang được chương trình khác dùng, DocSearch báo một lần rồi vẫn chạy bình thường.
- Muốn máy đỡ bận, bấm **Tạm dừng** ở thanh dưới cùng, hoặc chọn **Thoát và dừng lập chỉ mục** ở khay.
- DocSearch có thể hiện thông báo khi cập nhật xong hoặc khi có tệp không đọc được. Bạn tắt thông báo trong **Cài đặt**.

## 10. Khi gặp sự cố

- *Tệp đã được chuyển đi hoặc xóa.* Thông báo này hiện khi tệp không còn ở chỗ cũ. Bấm **Cập nhật ngay** để DocSearch cập nhật lại.
- *Tệp có mật khẩu.* DocSearch không đọc được tệp này. Mở tệp bằng chương trình gốc và nhập mật khẩu tại đó. Tệp vẫn nằm trong tab **Hoạt động**, mục **Sự cố**.
- *Không có kết quả.* Kiểm tra lại chính tả và dấu. Thử chọn cách tìm **Thông thường**, tick **Cho phép sai khác nhỏ về chính tả**, và kiểm tra lại các bộ lọc loại tệp, thư mục và ngày. Nếu có dòng **Chỉ mục chưa đầy đủ**, một số tệp scan có thể chưa đọc xong.
- *Word không mở được khi xem trước.* Máy cần có Microsoft Word. Đóng các hộp thoại đang mở trong Word rồi thử lại. Nếu vẫn không được, khung chỉ hiện chữ của tệp.
- *Tệp bị hỏng, rỗng, sai đuôi hoặc không hỗ trợ.* Các tệp này nằm trong tab **Hoạt động**, mục **Sự cố**, kèm lý do. Sau khi tệp được sửa, bấm **Thử lại**.
- *Tệp đang được mở.* DocSearch sẽ tự thử lại sau.
- *Thông báo "Không thực hiện được thao tác này" hoặc "Không in được tệp".* Thao tác bị lỗi. Chi tiết được ghi trong nhật ký. Hãy báo cho người hỗ trợ máy của bạn.

## 11. Riêng tư

- DocSearch chạy trên máy tính của bạn và không cần mạng. Tài liệu, từ tìm kiếm và kết quả không được gửi đi đâu.
- DocSearch chỉ đọc tệp gốc. Tệp gốc không bao giờ bị thay đổi, di chuyển hay xóa.
- Dữ liệu của DocSearch nằm trong thư mục **DocSearch** ở thư mục dữ liệu ứng dụng của Windows (biến môi trường LOCALAPPDATA). Thư mục này gồm chỉ mục tìm kiếm, bản sao tìm kiếm được, bản xem trước tệp Word và nhật ký.
- Bản xem trước tệp Word là một bản PDF do Word tạo. Bản này được giữ trong thư mục dữ liệu, tổng dung lượng tối đa khoảng 500 MB. Bản cũ nhất sẽ bị xóa trước. Khi tệp gốc thay đổi, bản xem trước cũ bị xóa và tạo lại.
- Thư mục dữ liệu chứa chữ trong tài liệu của bạn. Hãy giữ nó trong tài khoản Windows của bạn và không chia sẻ cho người khác.
