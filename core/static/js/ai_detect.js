document.addEventListener('DOMContentLoaded', function() {
    const fileInput = document.getElementById('ai-file');
    const btnProcess = document.getElementById('btn-process');
    const resultArea = document.getElementById('result-area');
    const resImg = document.getElementById('res-img');
    const resVid = document.getElementById('res-vid');
    const statusBox = document.getElementById('status-box');
    const geminiText = document.getElementById('gemini-text');
    const fileNameDisplay = document.getElementById('file-name-display'); // DOM hiển thị tên file

    if (btnProcess && fileInput) {
        btnProcess.addEventListener('click', function() {
            const file = fileInput.files[0];
            if (!file) {
                alert("Bạn chưa chọn hình ảnh hoặc video để quét!");
                return;
            }

            // Đổi trạng thái nút khi đang tải
            btnProcess.disabled = true;
            btnProcess.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Hệ thống AI đang quét...`;
            resultArea.style.display = "block";
            geminiText.innerHTML = "Đang trích xuất đặc trưng sản phẩm...";
            statusBox.innerHTML = "";
            resImg.style.display = "none";
            resVid.style.display = "none";

            const formData = new FormData();
            formData.append("file", file);

            // Lấy CSRF token cho bảo mật Django
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

            fetch("/api/detect/", {
                method: "POST",
                body: formData,
                headers: { "X-CSRFToken": csrfToken }
            })
            .then(response => response.json())
            .then(data => {
                btnProcess.disabled = false;
                btnProcess.innerHTML = `<i class="fas fa-search"></i> Thực hiện quét AI`;

                if (data.status === "success") {
                    // Hiển thị ảnh/video xuất lỗi
                    if (data.is_video) {
                        resVid.src = data.file_url;
                        resVid.style.display = "block";
                        resVid.load();
                        resVid.play().catch(e => console.log("Lỗi autoplay: ", e));
                    } else {
                        resImg.src = data.file_url;
                        resImg.style.display = "block";
                    }

                    // Hiển thị khung trả lỗi
                    if (data.final_status === "PASS") {
                        statusBox.innerHTML = `<span style="background: #2ed573; color: black; padding: 6px 16px; border-radius: 5px; font-weight: bold;"><i class="fas fa-check-circle"></i> SẢN PHẨM PASS KHÔNG CÓ LỖI</span>`;
                    } else {
                        statusBox.innerHTML = `<span style="background: #ff4757; color: white; padding: 6px 16px; border-radius: 5px; font-weight: bold;"><i class="fas fa-exclamation-triangle"></i> XUẤT LỖI: ${data.total_errors} LỖI</span>`;
                    }
                    geminiText.innerText = data.analysis;
                } else {
                    geminiText.innerHTML = `<span style="color: #ff4757; font-weight: bold;">Lỗi hệ thống: ${data.message}</span>`;
                }
            })
            .catch(error => {
                btnProcess.disabled = false;
                btnProcess.innerHTML = `<i class="fas fa-search"></i> Thực hiện quét AI`;
                geminiText.innerHTML = `<span style="color: #ff4757; font-weight: bold;">Không thể kết nối đến máy chủ AI.</span>`;
            });
        });
    }

    // HIỂN THỊ TÊN FILE THAY VÌ BẬT ALERT
    if (fileInput) {
        fileInput.addEventListener('change', function() {
            if (fileInput.files.length > 0) {
                fileNameDisplay.textContent = `Đã nạp: ${fileInput.files[0].name}`;
                fileNameDisplay.style.display = "block"; // Hiện dòng chữ lên
            } else {
                fileNameDisplay.style.display = "none"; // Ẩn đi nếu người dùng hủy chọn file
            }
        });
    }
});