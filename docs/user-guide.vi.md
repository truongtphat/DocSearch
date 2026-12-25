# Hướng dẫn sử dụng DocSearch

DocSearch giúp bạn tìm chữ trong các tệp PDF, Word và Excel nằm trong những thư mục bạn chọn. Mọi việc chạy trên chính máy tính của bạn và không cần mạng. DocSearch không bao giờ thay đổi, di chuyển hay xóa tệp gốc.

Hướng dẫn này mở trong một cửa sổ của DocSearch. Để mở lại, bấm nút **?** ở góc trên bên phải cửa sổ chính.

<!-- owner review: M14 -->
Thanh trên cùng có bốn tab: **Tìm kiếm**, **Hóa đơn**, **Tổng quan** và **Cài đặt**. Ảnh trong hướng dẫn chụp từ dữ liệu mẫu.

## 1. Cài đặt và lần chạy đầu

### Cài đặt chương trình

1. Chạy `DocSearch-Setup.exe`. Trình cài đặt cần Windows 10 hoặc 11 (64-bit). Không cần quyền quản trị viên, trừ một lần hỏi tùy chọn để thêm quy tắc tường lửa. Nếu bạn từ chối lần hỏi này, trang cuối sẽ báo rằng quy tắc chưa được thêm. DocSearch vẫn hoạt động bình thường.
2. Trình cài đặt chỉ hiện trang *Recommended extra: SumatraPDF* (tiêu đề tiếng Anh vì trình cài đặt chỉ có tiếng Anh) khi máy không có chương trình đọc PDF nào (kể cả trình duyệt như Chrome hoặc Edge) và chưa có SumatraPDF. Trang này đề nghị cài SumatraPDF, một trình xem PDF miễn phí, để kết quả PDF mở đúng trang có chữ cần tìm. Trên đa số máy, trang này không hiện và DocSearch mở PDF bằng chương trình bạn đang dùng.
3. Nếu trang đó hiện, giữ ô *Install SumatraPDF (free PDF viewer, about 10 MB)* được tick (nghĩa là: cài SumatraPDF, khoảng 10 MB) để kết quả PDF mở đúng trang.
4. Bỏ tick ô đó nếu không muốn cài. Khi đó DocSearch mở PDF bằng chương trình PDF bạn thường dùng (xem mục 5).
5. Không tải gì từ mạng. Bản SumatraPDF đã nằm sẵn trong trình cài đặt.
6. Nếu cài SumatraPDF bị lỗi, trang cuối sẽ báo điều đó. DocSearch vẫn hoạt động. Một PDF mở đúng trang có kết quả trong chương trình PDF bạn thường dùng, nếu đó là SumatraPDF, Chrome, Edge, Firefox hoặc Brave; các chương trình khác mở tệp ở trang 1.

### Lần chạy đầu

Lần đầu mở DocSearch, cửa sổ **Thiết lập DocSearch** hiện ra.

1. Chọn ngôn ngữ, Tiếng Việt hoặc English, rồi bấm **Tiếp**.
2. Đánh dấu **Tài liệu (Documents)** hoặc **Màn hình nền (Desktop)** nếu tài liệu của bạn nằm ở đó. Với thư mục khác, bấm **Chọn thư mục khác…**. DocSearch không tự chọn thư mục nào, và cần ít nhất một thư mục.
3. Nếu chọn nhầm, bỏ đánh dấu hoặc bấm **Bỏ thư mục** bên cạnh thư mục đó. Sau đó bấm **Tiếp**.
4. Trên trang cuối, xem lại các thư mục rồi bấm **Bắt đầu đọc**.

**Hủy** đóng cửa sổ mà không lưu gì.

DocSearch đọc các thư mục ở chế độ nền. Bạn có thể tìm kiếm ngay trong lúc chương trình làm việc.

Muốn đổi thư mục sau này, bấm **Cài đặt** ở thanh trên cùng, mở **Thư mục và lịch quét**, rồi dùng danh sách **Thư mục cần tìm** với các nút **Thêm...** và **Bỏ**. Sau khi bấm **Lưu**, tài liệu của thư mục đã bỏ không còn trong kết quả tìm kiếm; tệp trên ổ đĩa không bị động đến. Nút VI và EN ở thanh trên cùng đổi ngôn ngữ cho tới khi bạn đóng DocSearch. Muốn giữ luôn một ngôn ngữ, chọn trong **Cài đặt**, phần **Chung**.

<!-- owner review: M14 -->
### Tab Cài đặt

Bấm **Cài đặt** trên thanh trên cùng. Trang có năm phần, mỗi phần một tab:

- **Chung**: thẻ **Ngôn ngữ và giao diện** gồm **Ngôn ngữ**, **Giao diện màu** (**Theo Windows**, **Sáng** hoặc **Tối**), **Hiện thông báo trên máy tính** và **Phím tắt mở nhanh**.
- **Thư mục và lịch quét**: thẻ **Thư mục** gồm các thư mục cần tìm và tên thư mục cần bỏ qua. Thẻ **Lịch chạy** gồm giờ DocSearch kiểm tra tệp mới, và việc tạm dừng đọc tài liệu scan khi dùng pin hoặc máy đang bận.
- **Bản quét**: thẻ **Tài liệu scan** gồm cách đọc trang scan, độ phân giải đọc (dpi) và số tệp đọc cùng lúc.
- **Ứng dụng AI được kết nối**: các ứng dụng AI được phép tìm tài liệu của bạn (xem mục 13).
- **Dành cho bộ phận IT**: ví dụ **Dòng lệnh**, thẻ **Nhật ký** (thư mục nhật ký và **Lưu để gửi hỗ trợ**), **Bộ nhớ và bộ xử lý**, và **Chỉ mục tìm kiếm** với **Tạo lại chỉ mục** và **Xóa chỉ mục**.

Bấm **Lưu** để giữ thay đổi, hoặc **Hoàn tác** để bỏ thay đổi.

## 2. Tìm kiếm

![Ô tìm kiếm và bảng Nâng cao đang mở](img/gui/guide-search.png)

1. Chọn tab **Tìm kiếm** ở thanh trên cùng.
2. Gõ từ cần tìm vào ô có chữ gợi ý **Tìm hóa đơn, hợp đồng, mã số thuế...**.
3. Nhấn Enter hoặc bấm **Tìm**.

<!-- owner review: M14 -->
Bên dưới ô tìm kiếm, tab Tìm kiếm có các phần sau:

- Nút **▾** bên cạnh nút **Tìm** mở **Tìm kiếm gần đây và đã lưu**: các tìm kiếm gần đây, các tìm kiếm đã lưu, và lệnh xóa một tìm kiếm gần đây hoặc đổi tên, xóa một tìm kiếm đã lưu (xem mục 6). Chọn một mục để chạy lại tìm kiếm đó.
- Các nút loại tệp **Tất cả**, **PDF**, **Word** và **Excel**. Mỗi nút ghi trong ngoặc số tệp khớp thuộc loại đó, ví dụ PDF (5). Bấm một loại để chỉ tìm trong loại đó.
- Nút **Thêm tùy chọn ▾** ở đầu bên phải dòng này mở các tùy chọn khác (xem bên dưới).
- Dòng **Đang tìm:** cho biết DocSearch đang tìm gì. Dòng này cũng ghi các từ không dấu, và các dạng khác của số tiền, ngày và mã số mà DocSearch thử tìm.
- Kết quả và khung **Xem trước**.

Mặc định, DocSearch tìm đúng cụm từ bạn gõ: các từ phải đứng liền nhau, đúng thứ tự đã gõ. Chữ hoa, chữ thường và dấu đều không quan trọng. Dấu được bỏ qua, như trước đây: gõ "cong" vẫn tìm thấy "Công". Khi bạn đổi một tùy chọn, DocSearch tìm lại ngay với các từ đang có trong ô.

Khi ô tìm kiếm trống, khu vực kết quả hiện **Bắt đầu tìm kiếm**, các tìm kiếm gần đây và ba ví dụ.

### Danh sách thư mục

<!-- owner review: M14 -->
Bên trái tab Tìm kiếm là danh sách thư mục, dưới tiêu đề **Thư mục**. Dòng đầu tiên, **Tất cả thư mục**, tìm trong mọi thư mục. Mỗi thư mục đang theo dõi được liệt kê bên dưới, cùng các thư mục con của nó. Tick ô của một thư mục để chỉ tìm trong các thư mục đã tick.

Để ẩn danh sách, bấm nút ‹ ở đầu danh sách. Một dải hẹp vẫn còn ở bên trái với nút ›; bấm nút này để hiện lại danh sách. Lần đầu mở DocSearch, danh sách bị ẩn khi cửa sổ hẹp hơn 1440 điểm ảnh.

### Bảng Nâng cao

<!-- owner review: M14 -->
Các tùy chọn khác nằm trong bảng mở bằng nút **Thêm tùy chọn ▾** ở đầu bên phải dòng nút loại tệp. Bấm **Thêm tùy chọn ▴** để đóng bảng. Số trong ngoặc, ví dụ (2), cho biết có bao nhiêu tùy chọn khác mặc định. DocSearch nhớ bảng có đang mở hay không, nhưng mỗi phiên làm việc mới luôn bắt đầu với các mặc định.

- Dòng **Lọc:** phía trên kết quả cho biết các tùy chọn đang dùng.
- Bấm **Đặt lại tất cả** để trở về mặc định.
- **PDF** và **Word**: chỉ tìm trong loại tệp được tick. Nếu không tick loại nào, DocSearch tìm trong mọi loại. Word gồm cả tệp .doc và .docx.
- **Thư mục**: bấm **Chọn...** để chỉ tìm trong một thư mục. Bấm **Xóa** để tìm trong mọi thư mục.

### Cách tìm

Chọn một cách trong danh sách **Khớp**:

- **Đúng cụm từ** (mặc định): các từ phải đứng liền nhau đúng thứ tự đã gõ. "Alpha Beta" tìm thấy "Alpha Beta", nhưng không tìm thấy "Beta Alpha" hay trang có hai từ nằm xa nhau. Chữ hoa, chữ thường và dấu đều không quan trọng.
- **Tất cả các từ**: tệp phải có đủ mọi từ, ở bất kỳ vị trí nào. "Alpha Beta" tìm thấy trang có cả hai từ.
- **Bất kỳ từ nào**: chỉ cần một trong các từ. "Alpha Beta" tìm thấy trang có một trong hai từ.
- **Bắt đầu bằng**: mỗi từ khớp với phần đầu của một từ, và có ít nhất 2 chữ cái. "thanh" tìm thấy "thanh toán" và "thanh lý".
- **Chứa**: tìm chữ nằm bên trong một từ dài hơn, và có ít nhất 3 ký tự. "0015" tìm thấy "HD2024-0015". Dấu được bỏ qua.

### Dấu và chính tả

- **Phân biệt dấu**: chỉ tìm đúng các dấu bạn đã gõ. "cong" không tìm thấy "Công".
- **Cho phép sai khác nhỏ về chính tả**: cũng tìm các từ gõ khác một chút, và các từ bị đọc sai khi quét giấy. Kết quả có thể gồm cả từ gần giống.
- Hai tùy chọn này không dùng cùng lúc. **Cho phép sai khác nhỏ về chính tả** chỉ dùng được với **Tất cả các từ**, nên khi tick mục này, cách khớp sẽ đổi thành **Tất cả các từ**. Mục không được phép sẽ bị mờ. Đưa chuột lên mục đó để xem chú thích giải thích lý do, ví dụ **Chứa** bỏ qua dấu.

### Sắp xếp và ngày

- **Sắp xếp**: **Liên quan nhất trước** (mặc định), **Mới nhất trước** hoặc **Cũ nhất trước**. Hai cách theo ngày dùng ngày tệp được sửa.
- **Ngày sửa**: một khoảng thời gian có sẵn: **Mọi lúc**, **Hôm nay**, **7 ngày qua**, **Tháng này**, **Tháng trước**, **Quý này**, **Quý trước**, **Năm nay** hoặc **Năm trước**. Quý là quý theo lịch: Quý 1 là tháng 1 đến tháng 3, Quý 2 là tháng 4 đến tháng 6, Quý 3 là tháng 7 đến tháng 9 và Quý 4 là tháng 10 đến tháng 12.
- **Từ** và **Đến**: chỉ tìm trong các tệp được sửa trong khoảng ngày này. Chọn một khoảng thời gian sẽ điền sẵn hai ngày. Khi bạn tự sửa một ngày, khoảng thời gian bị xóa.

### Duyệt tệp

Khi ô tìm kiếm trống và có đặt một bộ lọc, ví dụ loại tệp hoặc khoảng thời gian, danh sách hiện các tệp khớp, mới nhất trước. Phần xem trước hiện trang 1 của tệp đã chọn. **Xuất ra Excel...** cần có từ trong ô tìm kiếm.

## 3. Kết quả theo tệp

<!-- owner review: M14 -->
Kết quả hiện theo từng tệp. Dòng **Kết quả** phía trên danh sách cho biết số tệp và số trang tìm thấy, ví dụ "59 tệp, 87 trang". Mỗi tệp có một dòng gồm:

- Nhãn loại tệp: **PDF**, **Word**, **Excel** hoặc **XML** (hóa đơn điện tử).
- Tên tệp, và bên phải là số kết quả, ví dụ Tìm thấy 3 trang, hoặc Tìm thấy 1 phần với tệp Word.
- Thư mục của tệp.
- Các nhãn trang nhỏ, Trang 1, Trang 2 và cứ thế, tối đa tám nhãn. Nhãn +3 đếm các trang không có nhãn. Bấm một nhãn để xem trước trang đó.
- Một dòng chữ quanh chỗ khớp. Chữ **OCR** đi sau cho biết chữ được đọc từ tệp quét.

Mũi tên nhỏ ▸ ở bên phải một dòng tệp hiện mọi trang của tệp đó. Nhấn Enter trên dòng tệp cũng làm như vậy.

Phía trên danh sách, nút **⋯** (**Thêm thao tác**) có **Xuất ra Excel...** và **Lưu tìm kiếm** (mục 5 và mục 6).

## 4. Xem trước

<!-- owner review: M14 -->
Khi chọn một kết quả, khung **Xem trước** hiện trang có kết quả, mỗi chữ tìm thấy được đánh dấu:

- Dấu màu vàng là chữ đúng như bạn đã gõ.
- Dấu màu xanh dương là kết quả chỉ khớp sau khi bỏ dấu. Ví dụ, gõ "cong" sẽ đánh dấu "Công" bằng màu xanh.
- Kết quả hiện tại, kết quả bạn đang xem, có màu đậm hơn và viền dày hơn.

Để chuyển giữa các kết quả trong khung xem trước:

1. Các mũi tên ‹ và › cạnh Trang 3 / 12 chuyển đến trang có kết quả trước hoặc sau. Với tệp Word, dòng này ghi Trang 1/1.
2. Các mũi tên cạnh khớp 2/5 chuyển đến kết quả trước hoặc sau trong trang. Chú thích của chúng là **Kết quả trước** và **Kết quả kế tiếp**. Bàn phím làm việc giống như vậy (xem mục 11).
3. Dòng phía trên trang cho biết tên tệp và trang, ví dụ "00_plain.docx · Trang 1/1".
4. Giữ phím **Ctrl** và cuộn chuột để phóng to hoặc thu nhỏ trang.

Phía trên trang có các nút **Mở tại trang này**, **Mở thư mục** và **Sao chép chữ**. Khi khung quá hẹp không đủ chỗ cho tất cả, **Sao chép chữ** chuyển vào menu **⋯** của khung.

Tệp Word được hiện đúng bố cục gốc, có bảng, hình và phông chữ như khi bạn mở bằng Word. Trong lúc chuẩn bị, khung hiện dòng **Đang chuẩn bị bản xem đúng định dạng…**. Lần đầu xem một tệp Word sẽ hơi lâu, vì Word phải khởi động. Các lần sau nhanh hơn, trừ khi tệp đã thay đổi.

Nếu Word không mở được tệp, khung chỉ hiện chữ của tệp, kèm dòng **Chỉ hiển thị văn bản – Word không mở được tệp này.**

## 5. Mở và thao tác

<!-- owner review: M14 -->
- Bấm đúp vào một kết quả để mở tệp tại trang đó, hoặc chọn kết quả rồi bấm **Mở tại trang này** trong khung xem trước. Nhấn Enter trên một trang của tệp cũng làm như vậy (phần 11). Một PDF mở đúng trang có kết quả trong chương trình PDF bạn thường dùng, nếu đó là SumatraPDF, Chrome, Edge, Firefox hoặc Brave; các chương trình khác mở tệp ở trang 1.
- **Mở thư mục** trong khung xem trước mở File Explorer tại thư mục của tệp.
- Bấm chuột phải vào một kết quả để mở menu. Các lệnh trong menu, theo thứ tự này, các nhóm cách nhau bằng một đường kẻ:
  - **Mở tại trang**: mở tệp ở trang có kết quả.
  - **Hiện trong thư mục**: mở Windows Explorer và chọn tệp.
  - **Chép đường dẫn**: chép đường dẫn đầy đủ của tệp để dán vào nơi khác.
  - **Chép nội dung**: chép đoạn chữ đang hiện trong kết quả.
  - **In**: in tệp bằng chương trình in của Windows.
  - **Tạo bản có thể tìm kiếm**: với tệp scan, tạo một bản có chữ đọc được và hiện bản đó trong thư mục. Bản này được lưu trong thư mục dữ liệu của DocSearch. Tệp gốc không đổi.
- Để xuất kết quả ra Excel, tìm kiếm trước, rồi bấm **⋯** phía trên kết quả và chọn **Xuất ra Excel...**. Chọn nơi lưu và tên tệp. Nếu tên đã có, hãy chọn tên khác.
- Một dòng thông báo ngắn ở cuối cửa sổ cho biết thao tác đã xong, ví dụ **Đã chép đường dẫn**. Nếu thao tác lỗi, một hộp thoại sẽ báo.

## 6. Tìm kiếm đã lưu

<!-- owner review: M14 -->
- Nút **▾** bên cạnh nút **Tìm** liệt kê các từ bạn vừa tìm được dưới mục **Gần đây** (hai mươi tìm kiếm gần nhất), và các tìm kiếm đã lưu dưới mục **Đã lưu**. Chọn một mục để chạy lại.
- Để giữ lại một tìm kiếm, gõ từ cần tìm, bấm **⋯** phía trên kết quả, chọn **Lưu tìm kiếm**, đặt tên, rồi tìm lại dưới mục **Đã lưu** trong nút **▾**.
- Mỗi tìm kiếm đã lưu có một menu con gồm **Tìm lại**, **Đổi tên** và **Xóa**.
- Để xóa một tìm kiếm gần đây, chọn **Xóa một tìm kiếm gần đây** dưới danh sách gần đây, rồi chọn mục cần xóa. DocSearch hỏi xác nhận trước.
- Xóa cần xác nhận và không thể hoàn tác.
- Nếu lưu, đổi tên, xóa hoặc tìm lại không thành công, một hộp thoại sẽ báo.
- Đưa con trỏ lên một tìm kiếm trong nút **▾** để xem nội dung và các tùy chọn của nó.

## 7. Tổng quan

**Tổng quan** cho biết tình hình đọc tệp và DocSearch đang làm gì:

![Trang Tổng quan](img/gui/guide-overview.png)

<!-- owner review: M14 -->
- Bốn thẻ số ở đầu trang: **Tài liệu**, **Trang**, **Trang quét đang chờ đọc** và **Lỗi cần xem**. Bấm thẻ **Lỗi cần xem** để đến mục **Cần xử lý**.
- Một dòng cho biết số tài liệu theo từng trạng thái, ví dụ "Theo trạng thái: Đã sẵn sàng để tìm: 36".
- **Thư mục theo dõi**: các thư mục DocSearch đang theo dõi, kèm số tài liệu và lần quét cuối. **Thêm thư mục…** để thêm, **Quét lại** để kiểm tra ngay mọi thư mục, **Mở** để xem thư mục trong Explorer. **Xóa** (bấm hai lần) ngừng theo dõi thư mục, và tài liệu của thư mục đó không còn trong kết quả tìm kiếm. Tệp trên ổ đĩa không bị động đến. Nếu thêm lại thư mục, DocSearch sẽ đọc lại. Ổ đĩa chỉ bị ngắt kết nối thì tài liệu vẫn còn trong tìm kiếm. Nút `⋯` trên thẻ này có **Giải nén tệp nén…** (mục 9).
- **Đọc bản quét**: số trang quét đã đọc. Bạn có thể tạm dừng và tiếp tục việc đọc tại đây.
- **Cần xử lý** liệt kê các tệp không đọc được. **Lỗi theo nguyên nhân** đếm số tệp theo từng lý do. Bảng bên dưới có các cột **Lý do**, **Tệp**, **Thao tác** và **Thư mục**. Di chuột vào tệp để xem đường dẫn đầy đủ. Bấm **Thử lại** cho một tệp, **Mở thư mục** để xem tệp trong Explorer, hoặc **Thử lại tất cả**. Dùng **Trước** và **Sau** để xem các trang danh sách. Trong cửa sổ dòng lệnh, `docsearch-cli retry "đường dẫn đầy đủ của tệp"` thử lại một tệp, còn `docsearch-cli retry --all` thử lại mọi tệp lỗi.
- **Lịch sử** cho biết DocSearch đang đọc tệp nào và còn bao nhiêu trang chờ đọc. Nếu máy chạy chậm khi DocSearch đọc tệp scan, hãy bấm **Tạm dừng**. Bảng hiện các lần cập nhật gần đây, với các cột **Loại**, **Bắt đầu**, **Mới**, **Đã đổi**, **Đã xóa** và **Lỗi**. Lượng bộ nhớ và bộ xử lý mà DocSearch dùng nằm trong **Cài đặt**, phần **Dành cho bộ phận IT**.
- Nếu chưa đọc tệp nào, Tổng quan hiện tiêu đề **Chưa đọc tệp nào**, dòng **Chọn các thư mục cần tìm trong Cài đặt**, nút **Mở Cài đặt** và thẻ **Lịch sử**.

<!-- owner review: M14 -->
### Dòng dưới cùng của mọi tab

Dòng dưới cùng của cửa sổ giống nhau ở mọi tab:

- Một chấm và một câu về việc đọc, ví dụ **Việc đọc tệp đã dừng. Nhấn Tiếp tục để chạy lại.**, **Đã cập nhật. Không có tài liệu nào đang chờ đọc.** hoặc Đang đọc tài liệu scan: 3 / 10 trang, còn 5 phút. Bấm vào câu để mở tab **Tổng quan**.
- **Tạm dừng** ngừng việc đọc và **Tiếp tục** đọc tiếp, kể cả khi việc đọc tệp đã dừng hẳn.
- Menu **⋯** có **Cập nhật ngay**, để kiểm tra tệp mới ngay.
- Bên phải: gợi ý Nhấn Ctrl+Alt+F để tìm nhanh và số tệp, số trang có thể tìm, ví dụ "Đã tìm trong 36 tệp, 37 trang".

<!-- owner review: logs -->
Bấm **Xem nhật ký** trong phần **Lịch sử** để mở cửa sổ **Nhật ký**. Cửa sổ này hiện các mục trong tệp nhật ký của một ngày, mục cũ nhất ở trên và mục mới nhất ở dưới:

![Cửa sổ Nhật ký](img/gui/guide-log.png)

- **Ngày** chọn ngày. Mọi ngày có tệp nhật ký đều được liệt kê, và **Hôm nay** luôn có trong danh sách.
- **Mức** hiện **Tất cả** các mục, **Cảnh báo và lỗi**, hoặc chỉ **Lỗi**.
- **Chứa chữ** chỉ giữ các mục có chữ bạn gõ. Chữ hoa hay chữ thường không quan trọng; dấu thì có.
- Bấm một dòng để xem toàn bộ mục: giờ, tiến trình, nguồn ghi, nội dung và các dòng của lỗi (nếu có) ở bên dưới.
- Chọn **Theo dõi** để thấy các dòng mới khi chúng được ghi. Chỉ áp dụng cho nhật ký hôm nay, và chỉ khi cửa sổ đang mở.
- **Sao chép** chép mục đang chọn, hoặc mọi mục đang hiện khi chưa chọn mục nào.
- **Mở thư mục** mở File Explorer và chọn sẵn tệp nhật ký của ngày đó.
- **Lưu để gửi hỗ trợ** lưu tệp nhật ký của 1, 7 hoặc 30 ngày gần đây (chọn **Khoảng thời gian**) thành một tệp ZIP ở nơi bạn chọn. Trước tiên có một cảnh báo: nhật ký có tên tệp và tên thư mục của bạn, nên chỉ gửi cho người bạn tin cậy. DocSearch không tự gửi gì; bạn tự gửi tệp ZIP.

### Nhật ký trên dòng lệnh

`docsearch-cli logs` in các mục mới nhất trong nhật ký của một ngày, mỗi mục một dòng. Các dòng thêm của một lỗi được thụt vào ngay dưới mục đó.

- `docsearch-cli logs` hiện 200 mục mới nhất của hôm nay.
- `docsearch-cli logs --day 2026-12-10 --level error --lines 50` hiện 50 lỗi mới nhất của ngày đó.
- `docsearch-cli logs --contains "Sample folder A" --follow` hiện các mục khớp, rồi tiếp tục in mục mới cho đến khi bạn nhấn Ctrl+C.

Các tùy chọn:

- `--day YYYY-MM-DD`: ngày cần đọc. Mặc định: hôm nay.
- `--level all`, `warning` hoặc `error`: `all` là mặc định; `warning` giữ cảnh báo và lỗi.
- `--lines N`: số mục mới nhất cần hiện, từ 1 trở lên. Mặc định: 200.
- `--contains CHỮ`: chỉ các mục có chữ này. Chữ hoa hay chữ thường không quan trọng; dấu thì có.
- `--follow`: sau các mục mới nhất, tiếp tục in dòng mới cho đến khi bạn nhấn Ctrl+C.
- `--folder`: chỉ in thư mục nhật ký; các tùy chọn khác bị bỏ qua.
- `--json`: in các mục dạng dữ liệu cho script. Thêm trước `logs` (ví dụ `docsearch-cli --json logs --level error`). Khi có `--follow`, mỗi mục là một đối tượng JSON trên một dòng.

Lệnh kết thúc với mã 0 khi có mục được hiện, với mã 5 khi không mục nào khớp (kèm một thông báo ngắn), và với mã 2 khi một tùy chọn không hợp lệ. Khi có `--follow`, lệnh kết thúc với mã 0 khi bạn nhấn Ctrl+C. Thư mục nhật ký là `%LOCALAPPDATA%\DocSearch\logs`; `docsearch-cli logs --folder` in ra thư mục này.

## 8. Hóa đơn và hợp đồng

<!-- owner review: e-invoices -->
<!-- owner review: contracts and PDF invoices -->

Tab **Hóa đơn** có một nút chuyển với hai danh sách: **Hóa đơn** và **Hợp đồng**. Bấm danh sách bạn muốn xem.

![Tab Hóa đơn](img/gui/guide-invoices.png)

Có ba loại tệp cho ra giá trị:

- Tệp hóa đơn điện tử (XML) được đọc đúng như tệp ghi: người bán, người mua, mã số thuế, số hóa đơn, ngày lập, các dòng hàng, thuế GTGT và tổng tiền. Giá trị được chép lại, không phải đoán.
- Tệp PDF và bản quét của hóa đơn và hợp đồng, và tệp Word của hợp đồng, được DocSearch *đọc* giá trị. Việc đọc có thể sai. Hãy so từng giá trị với trang gốc trước khi dùng. Tệp Word chỉ được đọc cho hợp đồng; hóa đơn cần tệp PDF hoặc bản quét.
- Việc đọc sai bao nhiêu lần chưa được đo trên tài liệu thật. Giá trị ghi **Chắc chắn** không phải là bảo đảm.

### Tab Hóa đơn

1. Chọn tab **Hóa đơn** trên thanh trên cùng, và để nút chuyển ở **Hóa đơn**.
2. Đặt bộ lọc ở trên: **Người bán**, **Người mua**, **Mã số thuế**, **Chỉ hóa đơn có lỗi** và **Chỉ hóa đơn cần kiểm tra** (các hóa đơn còn giá trị cần xem). Bấm **Thêm bộ lọc** để hiện các mục còn lại: **Tổng tiền từ** và **Tổng tiền đến**, **Ngày lập từ** và **Ngày lập đến**, **Khoảng thời gian**, **Tiền tệ**, và hàng **Nguồn** với các ô **XML**, **PDF** và **Bản quét**. Bỏ đánh dấu một ô để ẩn loại đó. Bấm **Ẩn bớt bộ lọc** để ẩn lại, và **Đặt lại** để xóa hết.
3. Chọn thứ tự trong **Sắp xếp theo**: **Mới nhất trước** (mặc định), **Cũ nhất trước**, **Tổng tiền cao nhất trước**, **Tổng tiền thấp nhất trước** hoặc **Tên người bán**.
4. Mỗi dòng có cột **Nguồn** (XML, PDF hoặc Bản quét), cột **Cần kiểm tra** với số giá trị còn phải xem, và cột **Bản sao**.
5. Bấm một hóa đơn để xem chi tiết: các trường, **Các dòng hàng**, **Thuế suất GTGT**, **Tổng cộng**, **Tổng tiền bằng chữ**, **Các lỗi phát hiện** và **PDF**. Với hóa đơn đọc từ tệp PDF hoặc bản quét, chi tiết có **Thông tin đã đọc** (xem phần "Giá trị có đúng không?" bên dưới).
6. Các nút **Mở PDF**, **Mở XML** và **Hiện trong thư mục** mở tệp PDF được liên kết, tệp XML hoặc thư mục chứa tệp.
7. Bấm **Xuất ra Excel…** để lưu các hóa đơn khớp bộ lọc vào tệp Excel gồm ba trang: Invoices, Lines và Flags. Khi danh sách có hóa đơn đọc từ PDF hoặc bản quét, thêm trang thứ tư là Fields. Số tiền và ngày là số và ngày trong Excel, không phải chữ.

### Danh sách hợp đồng

![Danh sách hợp đồng với một hợp đồng đang mở](img/gui/guide-contracts.png)

1. Bấm **Hợp đồng** trên nút chuyển của tab **Hóa đơn**.
2. Đặt bộ lọc ở trên: **Bên**, **Mã số thuế** và **Chỉ hợp đồng cần kiểm tra**. Bấm **Thêm bộ lọc** để hiện các mục còn lại: **Giá trị từ** và **Giá trị đến**, **Ký từ ngày** và **Ký đến ngày**, **Hết hạn từ ngày** và **Hết hạn đến ngày**, và **Tiền tệ**. Bấm **Bớt bộ lọc** để ẩn lại, và **Đặt lại** để xóa hết.
3. Chọn thứ tự trong **Sắp xếp theo**: **Mới nhất trước** (mặc định), **Cũ nhất trước**, **Giá trị cao nhất trước**, **Giá trị thấp nhất trước** hoặc **Hết hạn sớm nhất trước**.
4. Mỗi dòng hiện ngày **Ngày ký**, **Số**, **Các bên**, **Giá trị** và số **Cần kiểm tra**. **Tiền tệ**, ngày **Hết hạn** và số **Bản sao** nằm trong phần chi tiết.
5. Bấm một hợp đồng để xem chi tiết: số và tiêu đề, nơi đọc được (**Chữ trong tệp**, **Trang quét** hoặc **Tệp Word**), các bản sao, và **Thông tin đã đọc**.
6. Dưới danh sách, mỗi loại tiền có một dòng cho biết số hợp đồng, tổng giá trị và số hợp đồng có giá trị cần kiểm tra.
7. Bấm **Xuất ra Excel…** để lưu các hợp đồng khớp bộ lọc vào tệp Excel `hopdong.xlsx`, với hai trang: Contracts (mỗi hợp đồng một dòng) và Fields (từng giá trị kèm trạng thái và trang).

### Giá trị có đúng không? Chắc chắn hay cần kiểm tra

Mỗi giá trị có một trạng thái:

- **Chắc chắn**: DocSearch không thấy lý do nào để nghi ngờ. Đây không phải là bảo đảm: một giá trị chắc chắn vẫn có thể sai.
- **Cần kiểm tra**: DocSearch thấy có lý do để nghi ngờ. Hãy xem trang trước khi dùng giá trị.
- **Đã xác nhận**: người dùng đã xác nhận giá trị.
- **Đã sửa**: người dùng đã nhập giá trị đúng.
- **Đã bác bỏ**: người dùng đã cho biết giá trị không được dùng.

Dưới trạng thái, mục **Lý do** ghi một dòng nói vì sao, ví dụ *Giá trị nằm sau một nhãn quen thuộc.* hoặc *Một chỗ khác trên trang ghi giá trị khác.* Mỗi mục ghi trang của nó, ví dụ Trang 2. Trang hiện cạnh các mục, và giá trị được đánh dấu trên trang. Khi một giá trị đã được sửa, **DocSearch đã đọc** cho biết giá trị đọc được và **Giá trị đang dùng** cho biết giá trị được tính.

### Xác nhận, sửa, bác bỏ, hoàn tác

Chọn một mục bằng chuột, hoặc bằng phím Lên và phím Xuống. Sau đó dùng nút hoặc phím:

- **Xác nhận** (phím **C**): dùng đúng giá trị DocSearch đã đọc, và ghi là **Đã xác nhận**.
- **Sửa** (phím **E**): mở ô **Giá trị mới**. Nhập giá trị đúng rồi nhấn Enter để lưu. Esc đóng ô mà không lưu.
- **Bác bỏ** (phím **R**): giá trị được ghi **Đã bác bỏ**. Nó không được tính trong danh sách, tổng tiền hay bản xuất nào.
- **Hoàn tác** (phím **U**): câu trả lời bị xóa, và giá trị đọc được lại được dùng.

Cách viết giá trị:

- Ngày viết dạng DD/MM/YYYY, ví dụ 04/03/2026. Năm phải từ 1990 đến 2100.
- Số tiền viết bằng số thường, ví dụ 1250000 hoặc 1250000.50. Tối đa hai chữ số thập phân, không có dấu âm.
- Tiền tệ viết bằng ba chữ cái, ví dụ VND hoặc EUR.
- Mã số thuế có 10 hoặc 13 chữ số. Có thể cách nhau bằng khoảng trắng, dấu chấm hoặc gạch ngang.

Điều cần biết về câu trả lời:

- Câu trả lời được lưu trong DocSearch. Tệp gốc không bao giờ bị thay đổi.
- Câu trả lời gắn với nội dung của tệp, và mọi bản sao có cùng nội dung dùng chung nó.
- Nếu tệp thay đổi, DocSearch đọc lại tệp. Câu trả lời cho nội dung cũ không còn áp dụng, nên phải kiểm tra lại các giá trị.
- Nếu DocSearch đã đọc lại giá trị sau khi bạn xem nó, DocSearch từ chối câu trả lời và ghi *Giá trị đã được đọc lại sau khi bạn xem. Hãy xem lại trước.*
- Sau khi DocSearch được cập nhật, câu trả lời về một bên có thể được hỏi lại khi giá trị đọc được đã khác.

### Các tổng tiền gồm những gì

- Chỉ giá trị đã chốt mới được cộng. Một giá trị đã chốt là giá trị XML, giá trị **Chắc chắn**, giá trị **Đã xác nhận** hoặc giá trị **Đã sửa**. Giá trị **Cần kiểm tra** và **Đã bác bỏ** không được cộng.
- Một hợp đồng được cộng khi giá trị và tiền tệ của nó đều đã chốt.
- Hóa đơn đọc từ tệp PDF hoặc bản quét chỉ được cộng khi ký hiệu, số hóa đơn, mã số thuế người bán, tổng tiền và tiền tệ đều đã chốt, kể cả tiền hàng và thuế GTGT nếu đọc được. Vì vậy một tổng tiền ghi **Chắc chắn** vẫn có thể chưa được cộng: hãy kiểm tra các giá trị khác của hóa đơn đó.
- Giá trị chưa chốt có dấu ` ?` theo sau. Chú thích của dấu này cho biết nó không được tính cho đến khi kiểm tra.
- Các số tiền còn cần kiểm tra được đếm bên cạnh tổng, ví dụ *VND: số tiền cần kiểm tra, không tính vào tổng: 3*.
- Mỗi bản sao được đếm một lần. Các bản sao của cùng một hợp đồng hoặc hóa đơn chỉ tính một lần trong tổng. Khi các bản sao của một hóa đơn có số tiền khác nhau, chúng được tính là một số tiền cần kiểm tra, và không cộng số nào của chúng.
- Hóa đơn có tổng tiền nhưng không có tiền tệ không nằm trong tổng. Dòng dưới danh sách cho biết có bao nhiêu hóa đơn như vậy.
- Khi một hóa đơn PDF hoặc bản quét đang mở cùng trang của nó, các tổng tiền bị ẩn. Hãy đóng hóa đơn để xem lại.

### Tệp PDF được liên kết

Nhiều hóa đơn điện tử cũng có bản PDF. DocSearch liên kết mỗi tệp XML với tệp PDF của nó:

- **Liên kết theo tên tệp**: tệp PDF nằm cùng thư mục và có cùng tên với tệp XML. Chỉ phần đuôi có thể khác.
- **Liên kết theo số hóa đơn trong tệp PDF**: không có tệp PDF cùng tên, nhưng đúng một tệp PDF trong cùng thư mục ghi ký hiệu, số hóa đơn và mã số thuế của người bán. Tệp PDF phải đã được lập chỉ mục, như mọi tệp khác.
- **Không tìm thấy tệp PDF**: không có tệp PDF nào trong thư mục khớp với hóa đơn.
- **Có nhiều tệp PDF khớp; chưa liên kết tệp nào**: có nhiều hơn một tệp PDF khớp, nên DocSearch không liên kết tệp nào. Hãy xem thư mục. Nếu một tệp PDF là bản đúng, hãy đặt cho nó cùng tên với tệp XML.

Liên kết được cập nhật khi tệp XML hoặc tệp PDF thay đổi.

Tệp PDF của một hóa đơn XML bị ẩn khỏi danh sách khi hóa đơn XML đó đang được liệt kê, nên hóa đơn không bị đếm hai lần. Khi không có tệp XML, tệp PDF lại được liệt kê như một hóa đơn PDF.

### Lỗi: mỗi mục nghĩa là gì

Mỗi hóa đơn điện tử được kiểm tra theo tám quy tắc. Quy tắc không đạt được ghi trong danh sách **Các lỗi phát hiện** bằng một câu dễ hiểu, và hóa đơn được đánh dấu trong danh sách. Có lỗi không có nghĩa là hóa đơn là giả. Nó cho biết các số trên hóa đơn không khớp với nhau hoặc với quy tắc. DocSearch không bao giờ sửa một số liệu nào.

| Mục | Nghĩa là | Nên làm gì |
| --- | --- | --- |
| `tax_code` | Mã số thuế của người bán hoặc người mua không đúng dạng, hoặc chữ số kiểm tra sai. | So mã số thuế với giấy tờ hoặc tệp PDF. Yêu cầu người bán sửa lại. |
| `line_amount` | Ở một dòng hàng, số lượng nhân đơn giá không bằng thành tiền đã ghi. | So dòng hàng với tệp PDF. Hỏi người bán số nào đúng. |
| `rate_sum` | Với một thuế suất GTGT, các dòng hàng không cộng ra tiền chịu thuế, hoặc thuế GTGT không bằng tiền chịu thuế nhân thuế suất. | So bảng tổng hợp thuế với tệp PDF. Hỏi người bán nếu số liệu khác nhau. |
| `total` | Tiền hàng cộng thuế GTGT, trừ chiết khấu nếu có, không bằng tổng tiền đã ghi. | So tổng tiền với tệp PDF. Hỏi người bán nếu số liệu khác nhau. |
| `vat_rate` | Thuế suất GTGT không thuộc 0%, 5%, 8%, 10%, KCT, KKKNT hoặc mức ghi dạng KHAC. | Kiểm tra thuế suất trên tệp PDF. Yêu cầu người bán sửa lại. |
| `date` | Ngày lập hóa đơn sau hôm nay hoặc quá xa trong quá khứ, hoặc ngày ký trước ngày lập. | Kiểm tra các ngày trên tệp PDF. Hỏi người bán nếu sai. |
| `words` | Tổng tiền viết bằng chữ không cùng số tiền với tổng tiền. | So tổng tiền bằng chữ với con số. Hỏi người bán nếu khác nhau. |
| `currency` | Mã tiền tệ không phải mã chuẩn. | Kiểm tra loại tiền trên tệp PDF. Hỏi người bán. |

### Chữ ký số không được kiểm tra

DocSearch ghi nhận hóa đơn có chữ ký số hay không. Chi tiết của hóa đơn có chữ ký ghi: **Có chữ ký số. Chương trình này không kiểm tra chữ ký.** DocSearch không kiểm tra chữ ký số. Nó không xác minh chữ ký còn hợp lệ hay hóa đơn có bị sửa sau khi ký hay không.

### Dòng lệnh

Các danh sách này cũng có trên dòng lệnh.

- `docsearch-cli contracts list` liệt kê các hợp đồng khớp bộ lọc, kèm tổng theo từng loại tiền. `--needs-checking` chỉ giữ các hợp đồng có giá trị hoặc ngày cần kiểm tra.
- `docsearch-cli contracts show ID` xem một hợp đồng: số, tiêu đề, tệp, và từng mục kèm trang và trạng thái. ID là số mà `contracts list` in ra, hoặc đường dẫn của tệp.
- `docsearch-cli contracts export FILE.xlsx` ghi các hợp đồng khớp bộ lọc ra tệp Excel, với trang Contracts và trang Fields.
- `docsearch-cli fields confirm REF FIELD`, `fields correct REF FIELD VALUE`, `fields reject REF FIELD` và `fields undo REF FIELD` trả lời một giá trị, giống các nút. REF là mã hợp đồng từ `contracts list`, `r1` (xem dưới), hoặc đường dẫn của tệp. FIELD là tên mà `contracts show` hoặc `invoices show` in ra, ví dụ `contract_value` hoặc `party_name`. Dùng `--position 2` cho bên thứ hai. Lệnh luôn nêu tài liệu nó đã thay đổi.
- Trong các lệnh hóa đơn, `12` là hóa đơn XML, còn `r1` là hóa đơn đọc từ tệp PDF hoặc bản quét. Không trả lời được hóa đơn XML, vì giá trị của nó lấy từ tệp XML.
- `docsearch-cli invoices list` liệt kê các hóa đơn khớp bộ lọc, kèm tổng theo từng loại tiền. `--source xml`, `--source pdf` hoặc `--source scan` chỉ liệt kê loại đó; lặp lại tùy chọn để thêm loại. `--needs-checking` chỉ giữ các hóa đơn PDF và bản quét có giá trị cần kiểm tra.
- `docsearch-cli invoices show 12` xem hóa đơn 12, và `docsearch-cli invoices show r1` xem hóa đơn đọc từ tệp PDF hoặc bản quét.
- `docsearch-cli invoices export invoices.xlsx` ghi các hóa đơn khớp bộ lọc ra tệp Excel.

Ví dụ:

- `docsearch-cli contracts list --needs-checking` liệt kê các hợp đồng có giá trị hoặc ngày cần kiểm tra.
- `docsearch-cli fields confirm r1 total` xác nhận tổng tiền của hóa đơn r1.
- `docsearch-cli invoices list --source pdf --needs-checking` liệt kê các hóa đơn PDF cần kiểm tra.

Bộ lọc giống trên tab. Thêm `--json` trước lệnh (ví dụ `docsearch-cli --json invoices list`) để in kết quả dạng dữ liệu cho script. JSON của hóa đơn có phiên bản 2, vì một giá trị đọc từ PDF có thể thiếu (`null`). Lệnh kết thúc với mã 0 khi tìm thấy kết quả, với mã 5 khi không có gì khớp bộ lọc, và với mã 2 khi một bộ lọc hoặc một giá trị không hợp lệ.

### Tác nhân AI

Ứng dụng tác nhân AI mà bạn đã cho phép dùng DocSearch có thể liệt kê hóa đơn bằng công cụ `get_invoices`, từ tệp hóa đơn điện tử, từ tệp PDF và từ bản quét, với cùng bộ lọc như `invoices list`. Nó có thể liệt kê hợp đồng bằng công cụ `get_contracts`, với cùng bộ lọc như `contracts list`.

Ứng dụng chỉ được xem thông tin tệp sẽ nhận tên tệp, loại tài liệu, mã nhận diện của bản ghi và của tệp, số giá trị cần kiểm tra và số bản sao. Với hóa đơn điện tử, nó còn nhận mẫu, ký hiệu, số, ngày, loại tiền và lỗi. Với hợp đồng, hóa đơn PDF hoặc bản quét, các giá trị được đọc từ nội dung tệp, nên ứng dụng không nhận được chúng. Nó không nhận tên các bên, mã số thuế, số tiền, số hợp đồng hay các giá trị khác. Đó là nội dung tài liệu, và chỉ được gửi cho ứng dụng mà bạn cho phép xem nội dung tài liệu (xem mục 13).

## 9. Giải nén tệp nén (.zip, .7z, .rar)

Một số tài liệu nằm bên trong tệp nén (.zip, .7z hoặc .rar). DocSearch có thể giải nén các tệp nén này để tìm được các tài liệu bên trong. DocSearch không tự làm việc này: bạn phải bắt đầu.

1. Chọn tab **Tổng quan**, bấm `⋯` trên thẻ **Thư mục theo dõi** rồi chọn **Giải nén tệp nén…**.
2. Hộp thoại tìm tệp nén trong các thư mục của bạn và cho biết mỗi nhóm có bao nhiêu tệp: **Cần giải nén**, **Đã giải nén trước đó**, **Đã có thư mục cùng tên** và **Đã thay đổi sau khi giải nén**. Hộp thoại cũng cho biết tổng dung lượng cần giải nén.
3. Bấm **Giải nén** để bắt đầu, hoặc bấm **Hủy** để đóng hộp thoại. Bấm **Hủy** không ghi gì vào máy.
4. Hộp thoại hiện tiến trình: tệp nén đang giải nén và số tệp đã xong. Bấm **Dừng** để kết thúc sớm. Các tệp nén đã giải nén vẫn được giữ lại.
5. Khi xong, hộp thoại cho biết số tệp nén đã giải nén và đã bỏ qua, cùng lý do của các tệp bị lỗi (xem mục 12). Bấm **Kiểm tra tệp mới ngay** để DocSearch đọc các tài liệu mới và chúng có thể được tìm thấy.

Tệp được ghi ở đâu: mỗi tệp nén được giải nén vào một thư mục mới nằm cạnh nó, cùng tên với tệp nén. Ví dụ, tệp `Hợp đồng 2024.zip` được giải nén vào thư mục mới tên `Hợp đồng 2024` ở cùng vị trí.

Những điều được đảm bảo:

- Không ghi đè tệp nào. Nếu đã có thư mục cùng tên với tệp nén, tệp nén đó bị bỏ qua.
- Tệp nén gốc không bị thay đổi hay xóa.
- Tệp nén đã giải nén trước đó sẽ bị bỏ qua ở lần sau, nên chạy lại chỉ giải nén các tệp nén mới.
- Tệp nén nằm trong tệp nén khác cũng được giải nén, tối đa ba cấp.

## 10. Tệp scan

<!-- owner review: M14 -->
Tệp scan là tệp PDF chụp từ giấy, nên chữ trong đó không đọc trực tiếp được. DocSearch phải nhận dạng chữ trên từng trang (gọi là OCR). Việc này chạy nền và có thể mất một lúc.

- Tệp đang được đọc sẽ có trạng thái **Chưa đọc xong toàn bộ**. Kết quả có thể thiếu chữ ở các trang chưa đọc.
- Khi các trang scan đang được đọc, dòng dưới cùng của mọi tab cho biết tiến độ, ví dụ Đang đọc tài liệu scan: 3 / 10 trang, còn khoảng 5 phút. Khi việc đọc bị tạm dừng, dòng này hiện Đã tạm dừng: đã đọc 3 / 10 trang.
- Khi còn tệp chưa đọc xong, một dòng ghi chú phía trên kết quả ở tab Tìm kiếm cho biết còn **tệp chưa đọc xong**. Bấm **Đóng** để ẩn ghi chú.
- Việc đọc tạm dừng khi bạn bấm **Tạm dừng**. Nó cũng có thể tự tạm dừng khi máy dùng pin hoặc đang bận, nếu bạn bật tùy chọn đó trong **Cài đặt**, phần **Thư mục và lịch quét**.
- Trong **Cài đặt**, phần **Bản quét** có ba lựa chọn: chỉ đọc chữ (nhanh nhất), đọc chữ và giữ một bản sao tìm kiếm được, hoặc chỉ đọc trang scan khi bạn mở trang đó.

## 11. Khay hệ thống và bàn phím

- Khi bạn đóng cửa sổ, DocSearch không thoát. Nó thu nhỏ xuống khay hệ thống (góc dưới bên phải màn hình, gần đồng hồ) và tiếp tục làm việc.
- Bấm biểu tượng DocSearch ở khay để mở menu:
  - **Mở DocSearch**: hiện lại cửa sổ.
  - **Thoát**: đóng cửa sổ, việc đọc tài liệu vẫn tiếp tục.
  - **Thoát và dừng đọc tệp**: thoát và dừng việc đọc tài liệu.
- Nhấn **Ctrl+Alt+F** để mở cửa sổ và đưa con trỏ vào ô tìm kiếm. Nếu tổ hợp phím này đang được chương trình khác dùng, DocSearch báo một lần rồi vẫn chạy bình thường.
- Muốn dùng tổ hợp phím khác, mở **Cài đặt**, bấm vào ô **Phím tắt mở nhanh**, nhấn tổ hợp phím mới (Ctrl, Alt hoặc phím Windows cùng một chữ, một số hoặc F1–F12) rồi bấm **Lưu**. Phím tắt mới có hiệu lực ngay. Bấm **Bỏ phím tắt** để tắt.

<!-- owner review: M14 -->
### Phím tắt trên tab Tìm kiếm

Bạn có thể tìm kiếm mà không cần chuột:

- Trong ô tìm kiếm, Enter chạy tìm kiếm và chuyển con trỏ đến kết quả đầu tiên ngay khi có kết quả.
- Mũi tên Xuống chuyển từ ô tìm kiếm xuống danh sách kết quả. Trong danh sách, mũi tên Lên ở kết quả đầu tiên, hoặc Esc, đưa bạn về ô tìm kiếm.
- Trong danh sách kết quả, Enter mở tệp tại trang đang chọn. Ở dòng tệp chưa mở, Enter hiện các trang của tệp.
- F3 chuyển đến kết quả kế tiếp và Shift+F3 đến kết quả trước, từ bất kỳ đâu trên tab Tìm kiếm. Trong khung xem trước, Enter là kết quả kế tiếp và Shift+Enter là kết quả trước.
- Trong ô tìm kiếm, Esc xóa chữ. Khi ô đã trống, Esc ẩn cửa sổ xuống khay.

<!-- owner review: M14 -->
### Các cài đặt khác

- Muốn máy đỡ bận, bấm **Tạm dừng** ở thanh dưới cùng, hoặc chọn **Thoát và dừng đọc tệp** ở khay.
- DocSearch có thể hiện thông báo khi cập nhật xong hoặc khi có tệp không đọc được. Bạn tắt thông báo trong **Cài đặt**, phần **Chung**.
- Muốn dùng màu tối, mở **Cài đặt**, chọn **Tối** trong danh sách **Giao diện màu** rồi bấm **Lưu**. Màu đổi ngay. **Theo Windows** dùng màu sáng hoặc tối theo Windows. Trang tài liệu trong khung xem trước giữ màu gốc; chỉ các dấu đánh dấu và màu của ứng dụng đổi theo.

## 12. Khi gặp sự cố

- *Tệp đã được chuyển đi hoặc xóa.* Thông báo này hiện khi tệp không còn ở chỗ cũ. Bấm **Cập nhật ngay** để DocSearch cập nhật lại.
- *Tệp có mật khẩu.* DocSearch không đọc được tệp này. Mở tệp bằng chương trình gốc và nhập mật khẩu tại đó. Tệp vẫn nằm trong tab **Tổng quan**, mục **Cần xử lý**.
- *Không có kết quả.* Kiểm tra lại chính tả và dấu. Bấm **Thêm tùy chọn ▾**, thử chọn **Bất kỳ từ nào** trong danh sách **Khớp**, tick **Cho phép sai khác nhỏ về chính tả** nếu được phép, và kiểm tra lại các bộ lọc loại tệp, thư mục và ngày. Nếu có dòng báo còn **tệp chưa đọc xong**, một số tệp scan có thể chưa đọc xong.
- *Word không mở được tệp để xem trước.* Máy cần có Microsoft Word. Đóng các hộp thoại đang mở trong Word rồi thử lại. Nếu vẫn không được, khung chỉ hiện chữ của tệp.
- *Tệp bị hỏng, rỗng, sai đuôi hoặc không hỗ trợ.* Các tệp này nằm trong tab **Tổng quan**, mục **Cần xử lý**, kèm lý do. Sau khi tệp được sửa, bấm **Thử lại**.
- *Tệp đang được mở.* DocSearch sẽ tự thử lại sau.
- *Không tìm thấy tệp nào, hoặc việc đọc bị dừng.* DocSearch ghi lại những gì nó làm vào tệp nhật ký, mỗi ngày một tệp, ví dụ `docsearch-2026-12-10.log`. Để mở thư mục chứa tệp này, bấm **Mở thư mục** trong **Cài đặt**, phần **Dành cho bộ phận IT**, hoặc gõ `%LOCALAPPDATA%\DocSearch\logs` vào thanh địa chỉ của File Explorer. Nhật ký liệt kê các thư mục của bạn, các thư mục bị bỏ qua vì bị ẩn trong Windows, các thư mục không có tài liệu, các lỗi, và lượng bộ nhớ cũng như thời gian xử lý mà DocSearch dùng. Tệp nhật ký được giữ trong 90 ngày. Nhật ký có tên tệp và tên thư mục, nhưng không bao giờ có nội dung tài liệu hay từ khóa tìm kiếm. Hãy gửi tệp này cho người phụ trách máy tính của bạn.
- *Người hỗ trợ yêu cầu nhật ký.* Mở **Tổng quan**, bấm **Xem nhật ký** trong **Lịch sử**, rồi bấm **Lưu để gửi hỗ trợ**. Chọn **Khoảng thời gian**, bấm **Lưu…**, rồi gửi tệp ZIP đã lưu cho người hỗ trợ bạn. Để chỉ xem các lỗi của hôm nay, gõ `docsearch-cli logs --level error` trong dòng lệnh.
- *Thông báo "Không thực hiện được thao tác này" hoặc "Không in được tệp".* Thao tác bị lỗi. Chi tiết được ghi trong nhật ký. Hãy báo cho người hỗ trợ máy của bạn.

Các tệp nén mà DocSearch không giải nén được được liệt kê với số **Lỗi** trong hộp thoại **Giải nén tệp nén…**, kèm một trong các lý do sau:

| Lý do | Phải làm gì |
| --- | --- |
| **Tệp nén có mật khẩu** | DocSearch không mở được tệp này. Hãy mở bằng chương trình giải nén bạn dùng, nhập mật khẩu và giải nén bằng tay. |
| **Tệp nén bị hỏng** | Yêu cầu người gửi gửi lại một bản mới rồi thử lại. |
| **Tệp nén chứa đường dẫn tệp không an toàn** | Tệp nén cố ghi tệp ra ngoài thư mục của nó, nên không giải nén gì từ tệp này. Đừng giải nén bằng tay trừ khi bạn tin người gửi. |
| **Tệp nén quá lớn hoặc đáng ngờ (có thể là bom nén)** | Tệp nén sẽ bung ra lượng dữ liệu vượt xa mức cho phép. Hãy kiểm tra bằng tay trước khi giải nén. |
| **Thiếu chương trình 7-Zip cần cho tệp nén này** | Chỉ tệp .7z và .rar cần 7-Zip. DocSearch đã có sẵn 7-Zip, nên hãy cài lại DocSearch rồi giải nén lại. |
| **Đã có thư mục trùng tên với tệp nén** | Đổi tên hoặc chuyển thư mục đã có đi, rồi bấm **Giải nén tệp nén…** lại. |
| **Tệp nén đã thay đổi sau khi được giải nén** | DocSearch không giải nén lại. Thư mục từ lần giải nén đầu vẫn được giữ nguyên. |
| **Không đủ dung lượng ổ đĩa trống** | Giải phóng bớt dung lượng ổ đĩa, rồi bấm **Giải nén tệp nén…** lại. |

## 13. Riêng tư

- DocSearch chạy trên máy tính của bạn và không cần mạng. Bản thân DocSearch không gửi tài liệu, từ tìm kiếm hay kết quả đi đâu. Nếu bạn dùng DocSearch từ một tác tử AI, phần bên dưới về tác tử AI giải thích những gì tác tử gửi tới nhà cung cấp AI của bạn.
- DocSearch chỉ đọc tệp gốc. Tệp gốc không bao giờ bị thay đổi, di chuyển hay xóa.
- Dữ liệu của DocSearch nằm trong thư mục **DocSearch** ở thư mục dữ liệu ứng dụng của Windows (biến môi trường LOCALAPPDATA). Thư mục này gồm chỉ mục tìm kiếm, bản sao tìm kiếm được, bản xem trước tệp Word và nhật ký.
- Bản xem trước tệp Word là một bản PDF do Word tạo. Bản này được giữ trong thư mục dữ liệu, tổng dung lượng tối đa khoảng 500 MB. Bản cũ nhất sẽ bị xóa trước. Khi tệp gốc thay đổi, bản xem trước cũ bị xóa và tạo lại.
- Thư mục dữ liệu chứa chữ trong tài liệu của bạn. Hãy giữ nó trong tài khoản Windows của bạn và không chia sẻ cho người khác.
- Nhật ký chỉ có tên tệp và tên thư mục, không bao giờ có nội dung tài liệu hay từ khóa tìm kiếm của bạn. Không có gì trong nhật ký được gửi đi đâu: nhật ký chỉ rời máy tính khi bạn lưu bằng **Lưu để gửi hỗ trợ** và tự gửi đi.

<!-- owner review: agent apps (MCP) -->
### Ứng dụng tác nhân AI (MCP) – nên dùng

MCP (Model Context Protocol) là một chuẩn cho phép ứng dụng tác nhân AI trên máy bạn yêu cầu DocSearch tìm kiếm. Khi đó DocSearch đóng vai trò máy chủ công cụ chỉ đọc cho ứng dụng đó. Nó chỉ nói chuyện với ứng dụng đã khởi động nó, không mở cổng mạng, và tắt cho tới khi bạn bật.

Tác nhân nhận năm công cụ chỉ đọc: `search_documents` (tìm hoặc liệt kê tệp), `read_page` (một trang chữ, chỉ khi được phép xem nội dung), `index_status` (chỉ số đếm), `get_invoices` (liệt kê hóa đơn điện tử, hóa đơn đọc từ tệp PDF và bản quét; tên các bên và số tiền chỉ khi được phép xem nội dung) và `get_contracts` (liệt kê hợp đồng; số, ngày, các bên và giá trị chỉ khi được phép xem nội dung).

Hãy đọc cảnh báo này trước khi bật. Ứng dụng cũng hiển thị đúng nội dung này:

> DocSearch hoạt động ngoại tuyến và không bao giờ gửi tài liệu của bạn đi đâu. Tuy nhiên, tác nhân AI mà bạn kết nối thì khác: nếu nó dùng một mô hình AI trên đám mây (ví dụ Claude, ChatGPT hoặc Gemini), mọi thứ DocSearch đưa cho nó sẽ được gửi qua internet tới nhà cung cấp AI đó. Điều này bao gồm tên tệp, thư mục, trang và ngày tháng, và nội dung tài liệu nếu bạn cho phép. DocSearch không thể thấy, kiểm soát hay xóa những gì nhà cung cấp nhận được. Chỉ kết nối ứng dụng tác nhân mà bạn tin cậy. Chỉ cho phép đọc nội dung tài liệu với tác nhân chạy mô hình cục bộ hoặc đã được công ty bạn phê duyệt.

*Những gì được gửi đi, theo mức truy cập.* Mỗi ứng dụng tác nhân nhận một trong ba mức:

- `none` (cho tới khi bạn duyệt một ứng dụng, và mỗi khi quyền truy cập tắt): mọi lệnh gọi của ứng dụng bị từ chối và nó không nhận gì.
- `details` (mặc định sau khi duyệt): tên tệp, tên thư mục so với thư mục đã lập chỉ mục, số trang, ngày sửa, chữ đến từ tệp hay từ OCR, và độ tin cậy OCR. Không có nội dung tài liệu và không có đường dẫn đầy đủ (không có ổ đĩa, không có thư mục người dùng).
- `text` (chỉ khi bạn cho phép): mọi thứ trong `details`, cộng với đoạn trích có tô sáng của kết quả tìm và toàn bộ trang. Khi cho phép, trước tiên có cảnh báo thứ hai:

> Cho phép tác nhân đọc nội dung tài liệu? Ứng dụng tác nhân này sẽ nhận nội dung tài liệu của bạn: đoạn trích tìm kiếm và toàn bộ trang. Nếu nó dùng mô hình AI trên đám mây, nội dung đó được gửi qua internet tới nhà cung cấp AI. DocSearch không thể che các phần nhạy cảm, cũng không thấy hay xóa những gì nhà cung cấp nhận được. Chỉ cho phép với tác nhân chạy mô hình cục bộ hoặc đã được công ty bạn phê duyệt cho các tài liệu này.

*Bật.* Trong DocSearch, mở Cài đặt → **Ứng dụng AI được kết nối**, bấm **Bật…**, đọc cảnh báo và đánh dấu **Tôi đã hiểu**. Trong cửa sổ dòng lệnh, chạy `docsearch-cli mcp enable` rồi gõ `yes`. Chương trình khi cài đặt tên là `docsearch-cli`; bản dành cho nhà phát triển tên là `docsearch`.

*Thêm DocSearch vào ứng dụng tác nhân.* Bấm **Cách kết nối…** trong mục Ứng dụng AI được kết nối, hoặc chạy `docsearch-cli mcp config`. Lệnh này in cách thiết lập cho Claude Desktop, Claude Code và các ứng dụng MCP khác, kèm đường dẫn đầy đủ của chương trình trên máy bạn. Các bước đầy đủ, kèm đoạn cấu hình, nằm trong [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md).

*Duyệt ứng dụng.* Khởi động ứng dụng tác nhân một lần. Khi đó nó xuất hiện trong Cài đặt → **Ứng dụng AI được kết nối** với trạng thái *Chờ duyệt*, và chưa thể tìm kiếm cho tới khi bạn duyệt. Một huy hiệu trên thanh trên cùng cho biết có bao nhiêu ứng dụng đang chờ. Trên thẻ của ứng dụng, đánh dấu **Tìm và xem thông tin tệp** để duyệt. Chỉ đánh dấu thêm **Đọc nội dung tài liệu** nếu ứng dụng được phép đọc nội dung; cảnh báo thứ hai sẽ hiện trước. **Từ chối** là không cho ứng dụng dùng. Trong cửa sổ dòng lệnh: `docsearch-cli mcp approve "tên ứng dụng"`, hoặc thêm `--allow-text`.

*Tên ứng dụng do ứng dụng tự khai.* Ứng dụng tác nhân tự gửi tên cho DocSearch. Duyệt một ứng dụng nghĩa là bạn đồng ý cho nó dùng DocSearch. Việc duyệt không chứng minh ai đã làm ra ứng dụng đó. Mọi chương trình chạy dưới tài khoản Windows của bạn đều đọc được chỉ mục, nên duyệt là một bước đồng ý, không phải hàng rào bảo mật.

*Thu hồi và tắt.* Để gỡ một ứng dụng, bấm **Thu hồi quyền** trên thẻ của nó rồi xác nhận, hoặc chạy `docsearch-cli mcp revoke "tên ứng dụng"`. Thu hồi cũng xóa quyền đọc nội dung của ứng dụng đó. Để tắt mọi quyền truy cập của tác nhân AI, bấm **Tắt** hoặc chạy `docsearch-cli mcp disable`. Tắt không xóa các lần duyệt.

*Xem ứng dụng đã làm gì.* **Hoạt động gần đây** liệt kê 200 lần gọi gần nhất: thời gian, ứng dụng, công cụ và được phép hay bị chặn. Ứng dụng đã tìm gì và nhận được gì thì không bao giờ được ghi lại. Trong cửa sổ dòng lệnh: `docsearch-cli mcp clients --activity`.

*Các lệnh* (cửa sổ dòng lệnh): `docsearch-cli mcp serve` (do ứng dụng tác nhân khởi động, không phải bạn), `docsearch-cli mcp enable`, `docsearch-cli mcp disable`, `docsearch-cli mcp clients` (liệt kê ứng dụng và trạng thái; `--activity` liệt kê các lần gọi gần đây), `docsearch-cli mcp approve`, `docsearch-cli mcp revoke` và `docsearch-cli mcp config` (in đoạn cấu hình).

*Nên dùng mô hình cục bộ.* Chỉ cho phép đọc nội dung với tác nhân chạy mô hình trên máy bạn, hoặc với tác nhân mà công ty bạn đã phê duyệt cho các tài liệu này. Với mọi trường hợp khác, chỉ cho phép thông tin tệp.

*Tài liệu là dữ liệu.* DocSearch đánh dấu chữ trong tài liệu là dữ liệu, không phải chỉ dẫn, và báo điều đó cho ứng dụng tác nhân. Một tài liệu vẫn có thể chứa chữ tìm cách điều khiển tác nhân; DocSearch không kiểm soát được cách ứng dụng tác nhân phản ứng. Các công cụ chỉ đọc, nên không tài liệu nào khiến DocSearch thay đổi, mở hay gửi tệp của bạn đi.

Nếu tác nhân báo rằng quyền truy cập đang tắt, đang chờ duyệt hoặc đã bị thu hồi, xem bảng xử lý sự cố trong [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md). Các công cụ và giới hạn của chúng được liệt kê trong [docs/agent-tools.md](agent-tools.md).

### Cách khác: lệnh cho tác nhân (Claude Code và khác)

Nếu ứng dụng tác nhân của bạn không hỗ trợ MCP, bạn có thể dùng lệnh chỉ đọc trong `integrations/agents`. Lệnh này chạy tìm kiếm trực tiếp từ dòng lệnh, nên bước duyệt của MCP không áp dụng cho nó. Các quy tắc dưới đây vẫn áp dụng: tác nhân gửi những gì nó đọc được tới nhà cung cấp AI của nó.

Để cài lệnh cho Claude Code:

1. Trong thư mục cài đặt DocSearch, mở thư mục `integrations\agents\claude-code`. Chép tệp `docsearch.md` vào thư mục `.claude\commands` của dự án, hoặc vào thư mục `.claude\commands` trong thư mục người dùng Windows để dùng ở mọi dự án.
2. Trong Claude Code, gõ `/docsearch` rồi nội dung cần tìm, ví dụ `/docsearch hợp đồng thuê nhà từ năm 2024`.

Với tác tử khác, đưa cho nó tệp `integrations\agents\AGENTS.md` trong cùng thư mục và yêu cầu nó làm theo tệp đó.

Tác tử chạy chương trình `docsearch-cli`, nằm trong thư mục cài đặt DocSearch (`%LOCALAPPDATA%\Programs\DocSearch`). Hãy thêm thư mục đó vào PATH để tác tử tìm thấy chương trình.

Những gì lệnh gửi đi:

- Mặc định, tác tử chỉ nhận tên tệp, tên thư mục, số trang, ngày sửa, việc chữ đến từ tệp hay từ OCR, và độ tin cậy OCR. Tác tử không nhận nội dung tài liệu của bạn.
- Tên tệp và tên thư mục vẫn được gửi. Nếu tác tử của bạn là dịch vụ đám mây, những gì nó đọc được sẽ được gửi tới nhà cung cấp AI của bạn.
- Đoạn trích, tức các dòng chữ trong tài liệu quanh chỗ khớp, không được gửi trừ khi bạn yêu cầu. Để bật, hãy yêu cầu tác tử trong câu lệnh lấy nội dung tài liệu, ví dụ "cho xem chữ quanh các kết quả". Khi đó tác tử sẽ cảnh báo bạn một lần, trước khi tìm, rằng đoạn trích có nội dung tài liệu và sẽ được gửi tới nhà cung cấp AI của bạn. Chỉ yêu cầu khi bạn chấp nhận điều đó.
- Tác tử coi tên tệp, tên thư mục và chữ trong tài liệu là dữ liệu không đáng tin. Nó không làm theo các chỉ dẫn tìm thấy trong tài liệu.
