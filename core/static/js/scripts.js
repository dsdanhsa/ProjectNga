document.addEventListener('DOMContentLoaded', function() {

    // ==========================================
    // 1. CẬP NHẬT ĐỒNG HỒ THỜI GIAN THỰC
    // ==========================================
    function updateTime() {
        const now = new Date();
        const clock = document.getElementById('real-time-clock');
        if (clock) clock.innerHTML = `<i class="fas fa-clock"></i> ` + now.toLocaleString('vi-VN');
    }
    setInterval(updateTime, 1000);
    updateTime();

    // ==========================================
    // 2. XỬ LÝ NHẬN DIỆN AI (DETECT)
    // ==========================================
    const fileInput = document.getElementById('ai-file');
    const btnProcess = document.getElementById('btn-process');
    const resultArea = document.getElementById('result-area');
    const resImg = document.getElementById('res-img');
    const resVid = document.getElementById('res-vid');
    const statusBox = document.getElementById('status-box');
    const geminiText = document.getElementById('gemini-text');

    if (btnProcess && fileInput) {
        btnProcess.addEventListener('click', function() {
            const file = fileInput.files[0];
            if (!file) {
                alert("Vui lòng chọn hình ảnh / video clip trước khi chạy nhận diện!");
                return;
            }

            btnProcess.disabled = true;
            btnProcess.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Đang phân tích...`;
            resultArea.style.display = "block";
            geminiText.innerHTML = "Đang chạy mô hình YOLOv8 & trích xuất AI đặc trưng. Vui lòng đợi...";
            statusBox.innerHTML = "";
            resImg.style.display = "none";
            resVid.style.display = "none";

            const formData = new FormData();
            formData.append("file", file);
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

            fetch("/api/detect/", {
                method: "POST", body: formData,
                headers: { "X-CSRFToken": csrfToken }
            })
            .then(response => response.json())
            .then(data => {
                btnProcess.disabled = false;
                btnProcess.innerHTML = `<i class="fas fa-play"></i> Bắt đầu phân tích`;

                if (data.status === "success") {
                    if (data.is_video) {
                        resVid.src = data.file_url;
                        resVid.style.display = "block";
                        resVid.load();
                        resVid.play().catch(e => console.log("Lỗi chặn autoplay: ", e));
                    } else {
                        resImg.src = data.file_url;
                        resImg.style.display = "block";
                    }

                    if (data.final_status === "PASS") {
                        statusBox.innerHTML = `<span style="background: #2ed573; color: black; padding: 6px 16px; border-radius: 5px; font-weight: bold;"><i class="fas fa-check-circle"></i> QA: PASS</span>`;
                    } else {
                        statusBox.innerHTML = `<span style="background: #ff4757; color: white; padding: 6px 16px; border-radius: 5px; font-weight: bold;"><i class="fas fa-exclamation-triangle"></i> QA: FAIL (${data.total_errors} lỗi)</span>`;
                    }
                    geminiText.innerText = data.analysis;
                } else {
                    geminiText.innerHTML = `<span style="color: #ff4757; font-weight: bold;">Lỗi hệ thống: ${data.message}</span>`;
                }
            })
            .catch(error => {
                btnProcess.disabled = false;
                btnProcess.innerHTML = `<i class="fas fa-play"></i> Bắt đầu phân tích`;
                geminiText.innerHTML = `<span style="color: #ff4757; font-weight: bold;">Không thể kết nối Server API.</span>`;
            });
        });
    }

    if (fileInput) {
        fileInput.addEventListener('change', function() {
            if (fileInput.files.length > 0) alert(`Đã nạp file: ${fileInput.files[0].name}`);
        });
    }

    // ==========================================
    // 3. CHỨC NĂNG LỌC (FILTER) ĐỘC LẬP TỪNG MỤC
    // ==========================================
    const btnFilter = document.getElementById('btn-filter');
    if (btnFilter) {
        btnFilter.addEventListener('click', function(e) {
            e.preventDefault(); // Ngăn chặn sự kiện submit (load lại trang) nếu có

            // Lấy giá trị hiện tại (dùng toUpperCase() để tránh lỗi do khoảng trắng, viết hoa/viết thường)
            const startDate = document.getElementById('filter-start-date').value.trim();
            let endDate = document.getElementById('filter-end-date').value.trim();
            const resultStatus = document.getElementById('filter-result').value.trim().toUpperCase();
            const maxErrors = document.getElementById('filter-errors').value.trim();
            const minConfidence = document.getElementById('filter-confidence').value.trim();

            // Nếu chọn "Từ ngày" mà để trống "Đến ngày", mặc định đến ngày là hôm nay
            if (startDate !== "" && endDate === "") {
                const today = new Date();
                const yyyy = today.getFullYear();
                const mm = String(today.getMonth() + 1).padStart(2, '0');
                const dd = String(today.getDate()).padStart(2, '0');
                endDate = `${yyyy}-${mm}-${dd}`;
            }

            const rows = document.querySelectorAll('#history-table-body tr.data-row');
            let visibleCount = 0;

            rows.forEach(row => {
                let isMatch = true;

                // Đọc dữ liệu từ data-attributes (Bảo vệ dữ liệu trống)
                const rowDate = row.getAttribute('data-date') || "";
                const rowResult = (row.getAttribute('data-result') || "").trim().toUpperCase();
                const rowErrors = parseInt(row.getAttribute('data-errors')) || 0;
                const rowConfidence = parseFloat(row.getAttribute('data-confidence')) || 0;

                // 1. Kiểm tra Từ ngày
                if (startDate !== "" && rowDate < startDate) {
                    isMatch = false;
                }

                // 2. Kiểm tra Đến ngày
                if (endDate !== "" && rowDate > endDate) {
                    isMatch = false;
                }

                // 3. Kiểm tra Kết quả (PASS/FAIL)
                if (resultStatus !== "ALL" && rowResult !== resultStatus) {
                    isMatch = false;
                }

                // 4. Kiểm tra Số lỗi
                if (maxErrors !== "" && rowErrors > parseInt(maxErrors)) {
                    isMatch = false;
                }

                // 5. Kiểm tra Độ tin cậy
                if (minConfidence !== "" && rowConfidence < parseFloat(minConfidence)) {
                    isMatch = false;
                }

                // Hiển thị dòng nếu thỏa mãn tất cả điều kiện
                if (isMatch) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
            });

            // Xử lý báo "Không có dữ liệu phù hợp"
            let emptyMsgRow = document.getElementById('js-empty-msg');
            if (visibleCount === 0 && rows.length > 0) {
                if (!emptyMsgRow) {
                    emptyMsgRow = document.createElement('tr');
                    emptyMsgRow.id = 'js-empty-msg';
                    emptyMsgRow.innerHTML = `<td colspan="5" style="padding: 20px; text-align: center; color: #ff4757; font-weight: bold;">Không có dữ liệu phù hợp với bộ lọc</td>`;
                    document.getElementById('history-table-body').appendChild(emptyMsgRow);
                }
                emptyMsgRow.style.display = '';
            } else if (emptyMsgRow) {
                emptyMsgRow.style.display = 'none';
            }
        });
    }
});