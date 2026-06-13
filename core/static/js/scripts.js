document.addEventListener('DOMContentLoaded', function () {

    // ══════════════════════════════════════════════════════════
    // 1. REAL-TIME CLOCK
    // ══════════════════════════════════════════════════════════
    function updateTime() {
        var clock = document.getElementById('real-time-clock');
        if (clock) clock.innerHTML = '<i class="fas fa-clock"></i> ' + new Date().toLocaleString('en-US');
    }
    setInterval(updateTime, 1000);
    updateTime();

    // ══════════════════════════════════════════════════════════
    // 2. TOAST NOTIFICATION
    // ══════════════════════════════════════════════════════════
    function showToast(message, type) {
        type = type || 'success';
        var existing = document.getElementById('qa-toast');
        if (existing) existing.remove();

        var palette = {
            success: { bg: '#27ae60', text: '#fff', icon: 'fa-check-circle' },
            error:   { bg: '#e74c3c', text: '#fff', icon: 'fa-exclamation-circle' },
            info:    { bg: '#2980b9', text: '#fff', icon: 'fa-info-circle' },
        };
        var c = palette[type] || palette.info;

        var toast = document.createElement('div');
        toast.id = 'qa-toast';
        toast.style.cssText = [
            'position:fixed', 'bottom:32px', 'right:32px', 'z-index:99999',
            'display:flex', 'align-items:center', 'gap:12px',
            'padding:14px 22px',
            'background:' + c.bg,
            'color:' + c.text,
            'border-radius:10px',
            'font-size:14px', 'font-weight:700',
            'box-shadow:0 6px 24px rgba(0,0,0,.45)',
            'max-width:460px', 'word-break:break-word',
            'animation:slideIn .25s ease',
        ].join(';');

        if (!document.getElementById('toast-style')) {
            var s = document.createElement('style');
            s.id = 'toast-style';
            s.textContent = '@keyframes slideIn{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:translateY(0)}}';
            document.head.appendChild(s);
        }

        toast.innerHTML =
            '<i class="fas ' + c.icon + '" style="font-size:20px;flex-shrink:0;"></i>' +
            '<span>' + message + '</span>';
        document.body.appendChild(toast);
        setTimeout(function () { if (toast.parentNode) toast.remove(); }, 4500);
    }

    // ══════════════════════════════════════════════════════════
    // CSRF HELPER
    // ══════════════════════════════════════════════════════════
    function getCsrf() {
        var el = document.querySelector('[name=csrfmiddlewaretoken]');
        if (el && el.value) return el.value;
        var m = document.cookie.match(/csrftoken=([^;]+)/);
        return m ? m[1] : '';
    }

    // ══════════════════════════════════════════════════════════
    // 3. AI DETECTION (legacy unified endpoint)
    // ══════════════════════════════════════════════════════════
    var fileInput  = document.getElementById('ai-file');
    var btnProcess = document.getElementById('btn-process');
    var resultArea = document.getElementById('result-area');
    var resImg     = document.getElementById('res-img');
    var resVid     = document.getElementById('res-vid');
    var statusBox  = document.getElementById('status-box');
    var geminiText = document.getElementById('gemini-text');
    var fileNameDisplay = document.getElementById('file-name-display');

    if (btnProcess && fileInput) {
        btnProcess.addEventListener('click', function () {
            var file = fileInput.files[0];
            if (!file) { alert('Vui lòng chọn hình ảnh hoặc video để quét!'); return; }

            btnProcess.disabled = true;
            btnProcess.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Hệ thống AI đang quét...';
            if (resultArea) resultArea.style.display = 'block';
            if (geminiText) geminiText.innerHTML = 'Đang trích xuất đặc trưng sản phẩm...';
            if (statusBox)  statusBox.innerHTML  = '';
            if (resImg) resImg.style.display = 'none';
            if (resVid) resVid.style.display = 'none';

            var fd = new FormData();
            fd.append('file', file);

            fetch('/api/detect/', { method: 'POST', body: fd, headers: { 'X-CSRFToken': getCsrf() } })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                btnProcess.disabled = false;
                btnProcess.innerHTML = '<i class="fas fa-search"></i> Thực hiện quét AI';

                if (data.status === 'success') {
                    if (data.is_video) {
                        if (resVid) { resVid.src = data.file_url; resVid.style.display = 'block'; resVid.load(); resVid.play().catch(function(e){ console.log("Lỗi autoplay: ", e) }); }
                    } else {
                        if (resImg) { resImg.src = data.file_url; resImg.style.display = 'block'; }
                    }
                    if (statusBox) {
                        if (data.final_status === 'PASS') {
                            statusBox.innerHTML = '<span style="background:#2ed573;color:#000;padding:6px 16px;border-radius:5px;font-weight:bold;"><i class="fas fa-check-circle"></i> SẢN PHẨM PASS KHÔNG CÓ LỖI</span>';
                        } else {
                            statusBox.innerHTML = '<span style="background:#ff4757;color:#fff;padding:6px 16px;border-radius:5px;font-weight:bold;"><i class="fas fa-exclamation-triangle"></i> XUẤT LỖI: ' + data.total_errors + ' LỖI</span>';
                        }
                    }
                    if (geminiText) geminiText.innerText = data.analysis;
                } else {
                    if (geminiText) geminiText.innerHTML = '<span style="color:#ff4757;font-weight:bold;">Lỗi hệ thống: ' + data.message + '</span>';
                }
            })
            .catch(function () {
                btnProcess.disabled = false;
                btnProcess.innerHTML = '<i class="fas fa-search"></i> Thực hiện quét AI';
                if (geminiText) geminiText.innerHTML = '<span style="color:#ff4757;font-weight:bold;">Không thể kết nối đến máy chủ AI.</span>';
            });
        });
    }

    if (fileInput) {
        fileInput.addEventListener('change', function () {
            if (fileInput.files.length > 0) {
                showToast('Đã nạp: ' + fileInput.files[0].name, 'info');
                if(fileNameDisplay) {
                    fileNameDisplay.textContent = 'Đã nạp: ' + fileInput.files[0].name;
                    fileNameDisplay.style.display = "block";
                }
            } else {
                if(fileNameDisplay) fileNameDisplay.style.display = "none";
            }
        });
    }

    // ══════════════════════════════════════════════════════════
    // 4. FILTER
    // ══════════════════════════════════════════════════════════
    var btnFilter = document.getElementById('btn-filter');
    if (btnFilter) {
        btnFilter.addEventListener('click', function (e) {
            e.preventDefault();

            var startDate     = document.getElementById('filter-start-date').value.trim();
            var endDateEl     = document.getElementById('filter-end-date');
            var endDate       = endDateEl ? endDateEl.value.trim() : '';
            var resultStatus  = document.getElementById('filter-result').value.trim().toUpperCase();
            var maxErrors     = document.getElementById('filter-errors').value.trim();
            var minConfidence = document.getElementById('filter-confidence').value.trim();

            if (startDate !== '' && endDate === '') {
                var t  = new Date();
                endDate = t.getFullYear() + '-' +
                          String(t.getMonth() + 1).padStart(2, '0') + '-' +
                          String(t.getDate()).padStart(2, '0');
            }

            var rows = document.querySelectorAll('#history-table-body tr.data-row');
            var visibleCount = 0;

            rows.forEach(function (row) {
                var ok = true;
                var rowDate  = row.getAttribute('data-date')       || '';
                var rowRes   = (row.getAttribute('data-result')    || '').trim().toUpperCase();
                var rowErr   = parseInt(row.getAttribute('data-errors'))      || 0;
                var rowConf  = parseFloat(row.getAttribute('data-confidence')) || 0;

                if (startDate !== ''   && rowDate < startDate)                     ok = false;
                if (endDate   !== ''   && rowDate > endDate)                       ok = false;
                if (resultStatus !== 'ALL' && rowRes !== resultStatus)             ok = false;
                if (maxErrors !== ''   && rowErr  > parseInt(maxErrors))           ok = false;
                if (minConfidence !== '' && rowConf < parseFloat(minConfidence))   ok = false;

                row.style.display = ok ? '' : 'none';
                if (ok) visibleCount++;
            });

            var chkAll = document.getElementById('chk-select-all');
            if (chkAll) chkAll.checked = false;
            updateSelectedCount();

            var emptyMsg = document.getElementById('js-empty-msg');
            if (visibleCount === 0 && rows.length > 0) {
                if (!emptyMsg) {
                    emptyMsg = document.createElement('tr');
                    emptyMsg.id = 'js-empty-msg';
                    emptyMsg.innerHTML = '<td colspan="7" style="padding:20px;text-align:center;color:#ff4757;font-weight:bold;">No data matches the selected filters</td>';
                    document.getElementById('history-table-body').appendChild(emptyMsg);
                }
                emptyMsg.style.display = '';
            } else if (emptyMsg) {
                emptyMsg.style.display = 'none';
            }
        });
    }

    // ══════════════════════════════════════════════════════════
    // 5. CHECKBOX — SELECT / DESELECT
    // ══════════════════════════════════════════════════════════
    function updateSelectedCount() {
        var total  = document.querySelectorAll('.row-checkbox:checked').length;
        var el     = document.getElementById('selected-count');
        if (el) el.textContent = total + ' selected';
    }

    var tableBody = document.getElementById('history-table-body');
    if (tableBody) {
        tableBody.addEventListener('change', function (e) {
            if (e.target.classList.contains('row-checkbox')) {
                updateSelectedCount();
                var chkAll = document.getElementById('chk-select-all');
                if (chkAll && !e.target.checked) chkAll.checked = false;
            }
        });
    }

    var chkSelectAll = document.getElementById('chk-select-all');
    if (chkSelectAll) {
        chkSelectAll.addEventListener('change', function () {
            var visible = document.querySelectorAll(
                '#history-table-body tr.data-row:not([style*="display: none"])'
            );
            visible.forEach(function (row) {
                var chk = row.querySelector('.row-checkbox');
                if (chk) chk.checked = chkSelectAll.checked;
            });
            updateSelectedCount();
        });
    }

    // ══════════════════════════════════════════════════════════
    // 6. EXPORT EXCEL (BẢN ĐÃ FIX LỖI TẢI FILE)
    // ══════════════════════════════════════════════════════════
    var btnExport = document.getElementById('btn-export-excel');
    if (btnExport) {
        btnExport.addEventListener('click', function () {

            var checked = document.querySelectorAll(
                '#history-table-body tr.data-row .row-checkbox:checked'
            );

            if (checked.length === 0) {
                showToast('Please select at least 1 row before exporting!', 'error');
                return;
            }

            var ids = [];
            checked.forEach(function (chk) {
                var tr = chk.closest('tr');
                var id = tr ? tr.getAttribute('data-id') : null;
                if (id) ids.push(id);
            });

            if (ids.length === 0) {
                showToast('No valid IDs found. Please check the data.', 'error');
                return;
            }

            var csrf = getCsrf();
            if (!csrf) {
                showToast('CSRF token not found. Please reload the page.', 'error');
                return;
            }

            btnExport.disabled = true;
            btnExport.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Exporting…';

            fetch('/api/export-excel/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
                body: JSON.stringify({ ids: ids }),
            })
            .then(async function (response) {
                if (!response.ok) {
                    let errMessage = 'Server error ' + response.status;
                    try {
                        const errorData = await response.json();
                        errMessage = errorData.message || errMessage;
                    } catch (e) {
                        console.error("Không thể parse JSON lỗi từ server:", e);
                    }
                    throw new Error(errMessage);
                }

                var ct = response.headers.get('Content-Type') || '';
                if (ct.includes('application/json')) {
                    const errorData = await response.json();
                    throw new Error(errorData.message || 'Unexpected JSON response.');
                }

                var disp = response.headers.get('Content-Disposition') || '';
                var fnMatch = disp.match(/filename[^;=\n]*=\s*["']?([^"';\n]+)["']?/i);
                var fileName = fnMatch ? fnMatch[1].trim() : 'QA_Report.xlsx';

                const blob = await response.blob();
                return { blob: blob, fileName: fileName };
            })
            .then(function (result) {
                if (!result || !result.blob) return;

                var url  = URL.createObjectURL(result.blob);
                var link = document.createElement('a');
                link.href     = url;
                link.download = result.fileName;
                link.style.display = 'none';
                document.body.appendChild(link);
                link.click();

                setTimeout(function () {
                    document.body.removeChild(link);
                    URL.revokeObjectURL(url);
                }, 600);

                showToast('✅ Đã tải xuống file Excel thành công!', 'success');
            })
            .catch(function (err) {
                showToast('Xuất file thất bại: ' + err.message, 'error');
                console.error('[Export Excel Error]', err);
            })
            .finally(function () {
                btnExport.disabled = false;
                btnExport.innerHTML = '<i class="fas fa-file-excel"></i> Export Excel';
            });
        });
    }

}); // end DOMContentLoaded