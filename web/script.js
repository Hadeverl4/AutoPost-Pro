document.addEventListener('DOMContentLoaded', () => {
    // Custom Modal Helpers
    const customModal = document.getElementById('custom-modal');
    const modalTitle = document.getElementById('modal-title');
    const modalMessage = document.getElementById('modal-message');
    const modalBtnCancel = document.getElementById('modal-btn-cancel');
    const modalBtnOk = document.getElementById('modal-btn-ok');
    const modalInput = document.getElementById('modal-input');

    function showCustomAlert(title, message) {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalBtnCancel.style.display = 'none';
            modalBtnOk.textContent = 'OK';
            
            customModal.style.display = 'flex';
            setTimeout(() => customModal.classList.add('show'), 10);
            
            const handleOk = () => {
                cleanup();
                resolve();
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => customModal.style.display = 'none', 250);
                modalBtnOk.removeEventListener('click', handleOk);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
        });
    }

    function showCustomConfirm(title, message) {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalBtnCancel.style.display = 'inline-block';
            modalBtnCancel.textContent = 'Hủy';
            modalBtnOk.textContent = 'Xác nhận';
            
            customModal.style.display = 'flex';
            setTimeout(() => customModal.classList.add('show'), 10);
            
            const handleOk = () => {
                cleanup();
                resolve(true);
            };
            
            const handleCancel = () => {
                cleanup();
                resolve(false);
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => customModal.style.display = 'none', 250);
                modalBtnOk.removeEventListener('click', handleOk);
                modalBtnCancel.removeEventListener('click', handleCancel);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
            modalBtnCancel.addEventListener('click', handleCancel);
        });
    }

    function showCustomPrompt(title, message, defaultValue = "") {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalInput.style.display = 'block';
            modalInput.value = defaultValue;
            modalBtnCancel.style.display = 'inline-block';
            modalBtnCancel.textContent = 'Hủy';
            modalBtnOk.textContent = 'Lưu';
            
            customModal.style.display = 'flex';
            setTimeout(() => {
                customModal.classList.add('show');
                modalInput.focus();
                modalInput.select();
            }, 10);
            
            const handleOk = () => {
                const val = modalInput.value;
                cleanup();
                resolve(val);
            };
            
            const handleCancel = () => {
                cleanup();
                resolve(null);
            };
            
            const handleKeyPress = (e) => {
                if (e.key === 'Enter') {
                    handleOk();
                }
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => {
                    customModal.style.display = 'none';
                    modalInput.style.display = 'none';
                }, 250);
                modalBtnOk.removeEventListener('click', handleOk);
                modalBtnCancel.removeEventListener('click', handleCancel);
                modalInput.removeEventListener('keydown', handleKeyPress);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
            modalBtnCancel.addEventListener('click', handleCancel);
            modalInput.addEventListener('keydown', handleKeyPress);
        });
    }

    // Set default start time to tomorrow at 9 AM
    const startTimeInput = document.getElementById('start-time');
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(9, 0, 0, 0);
    
    // Format for datetime-local
    const tzoffset = tomorrow.getTimezoneOffset() * 60000;
    const localISOTime = (new Date(tomorrow - tzoffset)).toISOString().slice(0, 16);
    startTimeInput.value = localISOTime;

    // AI Prompt LocalStorage & Lock/Unlock
    const aiPromptInput = document.getElementById('ai-prompt');
    const btnLockPrompt = document.getElementById('btn-lock-prompt');
    const profileSelect = document.getElementById('profile-select');

    const DEFAULT_PROMPT = `Bạn là một chuyên gia sáng tạo nội dung đa nền tảng.
Dưới đây là kịch bản (script) của một video ngắn. Hãy viết tiêu đề và mô tả (description) tối ưu nhất cho kịch bản này trên 6 nền tảng: YouTube, TikTok, Facebook, Instagram, X (Twitter), Threads.

Yêu cầu phong cách:
- NGÔN NGỮ: Xuất ra MỘT ngôn ngữ là Tiếng Anh (English) mặc định. CHỈ xuất tiếng Việt nếu kịch bản có yêu cầu rõ ràng.
- Cấu trúc Hashtag: Hàng hashtag LUÔN LUÔN nằm ở dưới cùng của phần mô tả. KHÔNG BAO GIỜ đặt hashtag ở phần Tiêu đề (Title).
- Instagram: Tuyệt đối KHÔNG lấy Tiêu đề đưa vào phần Mô tả. Viết mô tả trực tiếp đi vào nội dung.
- YouTube: Tiêu đề giật gân vừa phải, chuẩn SEO, mô tả chi tiết, ngắt dòng rõ ràng.
- TikTok: Ngắn gọn, cuốn hút ngay dòng đầu, nhiều hashtag trending.
- Facebook/Instagram: Thân thiện, khơi gợi tương tác, hashtag vừa phải.
- X (Twitter): ĐẢM BẢO TUYỆT ĐỐI tổng độ dài (bao gồm hashtag) phải DƯỚI 280 KÝ TỰ. Nếu vượt quá sẽ bị lỗi không thể đăng bài.
- Threads: Ở Threads, việc gõ #hashtag sẽ nhảy thành thẻ Cộng đồng/Chủ đề. Do đó, hãy viết tự nhiên và chỉ dùng 1-2 hashtag cốt lõi.
- Thêm 1 dòng disclaimer nội dung video được lấy từ các nguồn trên internet (pexels, google images...) và cả AI generated.

Kịch bản video:
"{video_script}"`;

    function loadPromptForProfile() {
        const selectedProfile = profileSelect.value;
        const savedPrompt = localStorage.getItem(`savedAiPrompt_${selectedProfile}`);
        if (savedPrompt) {
            aiPromptInput.value = savedPrompt;
        } else {
            // Check if there is an old generic 'savedAiPrompt' we can migrate for 'browser_profile'
            if (selectedProfile === 'browser_profile' && localStorage.getItem('savedAiPrompt')) {
                aiPromptInput.value = localStorage.getItem('savedAiPrompt');
                localStorage.setItem(`savedAiPrompt_browser_profile`, aiPromptInput.value);
            } else {
                aiPromptInput.value = DEFAULT_PROMPT;
            }
        }
    }

    function savePromptForProfile() {
        const selectedProfile = profileSelect.value;
        localStorage.setItem(`savedAiPrompt_${selectedProfile}`, aiPromptInput.value);
    }

    // Save prompt on change
    aiPromptInput.addEventListener('input', savePromptForProfile);

    // Load prompt when profile changes and reset setup button state
    profileSelect.addEventListener('change', () => {
        loadPromptForProfile();
        
        const btnSetup = document.getElementById('btn-setup-profile');
        if (btnSetup) {
            btnSetup.innerHTML = '🔑 Đăng nhập Kênh';
            btnSetup.style.background = '';
            btnSetup.style.boxShadow = '';
            btnSetup.disabled = false;
        }
    });

    // Custom Profile Names Loading
    async function loadProfileNames() {
        const options = profileSelect.options;
        for (let i = 0; i < options.length; i++) {
            const opt = options[i];
            const savedName = localStorage.getItem(`profileName_${opt.value}`);
            if (savedName) {
                opt.text = savedName;
            }
        }
        
        try {
            const res = await fetch('/api/profile-names');
            const serverNames = await res.json();
            for (let i = 0; i < options.length; i++) {
                const opt = options[i];
                const serverName = serverNames[opt.value];
                if (serverName) {
                    opt.text = serverName;
                    localStorage.setItem(`profileName_${opt.value}`, serverName);
                }
            }
        } catch (e) {
            console.error("Lỗi đồng bộ tên profile từ máy chủ:", e);
        }
    }

    // Rename Profile functionality
    const btnRename = document.getElementById('btn-rename-profile');
    if (btnRename) {
        btnRename.addEventListener('click', async () => {
            const selectedOption = profileSelect.options[profileSelect.selectedIndex];
            const currentValue = selectedOption.text;
            
            const newName = await showCustomPrompt("Đổi tên Kênh", `Nhập tên hiển thị mới cho Kênh [${currentValue}]:`, currentValue);
            if (newName && newName.trim() !== "") {
                const trimmedName = newName.trim();
                selectedOption.text = trimmedName;
                localStorage.setItem(`profileName_${selectedOption.value}`, trimmedName);
                
                try {
                    await fetch('/api/rename-profile', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ profile: selectedOption.value, name: trimmedName })
                    });
                } catch (e) {
                    console.error("Lỗi đồng bộ tên profile lên máy chủ:", e);
                }
                
                await showCustomAlert("Thành công", `Đã đổi tên kênh thành: ${trimmedName}`);
            }
        });
    }

    // Initial load
    loadProfileNames();

    loadPromptForProfile();

    let isPromptLocked = false;
    btnLockPrompt.addEventListener('click', () => {
        isPromptLocked = !isPromptLocked;
        aiPromptInput.readOnly = isPromptLocked;
        if (isPromptLocked) {
            btnLockPrompt.textContent = '🔒';
            aiPromptInput.style.opacity = '0.7';
            aiPromptInput.style.cursor = 'not-allowed';
        } else {
            btnLockPrompt.textContent = '🔓';
            aiPromptInput.style.opacity = '1';
            aiPromptInput.style.cursor = 'text';
        }
    });

    // Elements
    const btnScan = document.getElementById('btn-scan');
    const btnAiGen = document.getElementById('btn-ai-gen');
    const videoList = document.getElementById('video-list');
    const videoCount = document.getElementById('video-count');

    let videos = [];

    btnScan.addEventListener('click', async () => {
        try {
            btnScan.textContent = "Đang quét...";
            const res = await fetch('/api/videos');
            const data = await res.json();
            videos = data.videos;
            videoCount.textContent = videos.length;
            
            const selectAllLabel = document.getElementById('select-all-label');
            const selectAllCheckbox = document.getElementById('select-all-checkbox');
            
            if (videos.length === 0) {
                videoList.innerHTML = `<div class="empty-state"><p>Chưa có video nào. Vui lòng thả video vào thư mục <code>uploads/</code> và quét lại.</p></div>`;
                btnScan.textContent = "🔄 Quét Video & Áp dụng Lịch";
                if (selectAllLabel) selectAllLabel.style.display = 'none';
                return;
            }

            renderVideos();
            applySchedule();
            btnScan.textContent = "🔄 Quét Lại & Cập Nhật Lịch";
            if (selectAllLabel) selectAllLabel.style.display = 'flex';
            if (selectAllCheckbox) selectAllCheckbox.checked = true;
        } catch (error) {
            console.error(error);
            await showCustomAlert("Lỗi", "Lỗi khi kết nối với máy chủ!");
            btnScan.textContent = "🔄 Quét Video & Áp dụng Lịch";
        }
    });

    // Select/Deselect All Videos logic
    const selectAllCheckbox = document.getElementById('select-all-checkbox');
    if (selectAllCheckbox) {
        selectAllCheckbox.addEventListener('change', (e) => {
            const isChecked = e.target.checked;
            const checkboxes = document.querySelectorAll('.video-select-checkbox');
            checkboxes.forEach(cb => {
                cb.checked = isChecked;
            });
        });
    }

    // Update select-all checkbox when individual checkboxes are checked/unchecked
    document.addEventListener('change', (e) => {
        if (e.target.classList.contains('video-select-checkbox')) {
            const selectAll = document.getElementById('select-all-checkbox');
            if (selectAll) {
                const checkboxes = Array.from(document.querySelectorAll('.video-select-checkbox'));
                const allChecked = checkboxes.every(cb => cb.checked);
                selectAll.checked = allChecked;
            }
        }
    });

    function isCardGenerated(card) {
        if (!card) return false;
        const selectors = ['.yt-title', '.yt-desc', '.tt-desc', '.fb-desc', '.ig-desc', '.x-desc', '.th-desc'];
        return selectors.some(sel => {
            const el = card.querySelector(sel);
            return el && el.value.trim() !== '';
        });
    }

    btnAiGen.addEventListener('click', async () => {
        if (videos.length === 0) {
            await showCustomAlert("Thông báo", "Vui lòng quét video trước!");
            return;
        }
        
        let activeCount = 0;
        let filledCount = 0;
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (isChecked) {
                activeCount++;
                if (isCardGenerated(card)) {
                    filledCount++;
                }
            }
        }
        
        if (activeCount === 0) {
            await showCustomAlert("Thông báo", "Vui lòng chọn ít nhất 1 video để tạo nội dung!");
            return;
        }

        // Ask the user if they want to skip existing content (default is Yes if resuming from crash)
        let skipExisting = false;
        if (filledCount > 0) {
            skipExisting = await showCustomConfirm(
                "Phát hiện nội dung có sẵn",
                `Có ${filledCount}/${activeCount} video đã có sẵn nội dung.\n\nBạn có muốn BỎ QUA chúng và chỉ tạo nội dung cho các video còn trống không?\n(Chọn "Xác nhận" để tiếp tục từ video bị treo trước đó, hoặc "Hủy" để viết lại toàn bộ từ đầu)`
            );
        }
        
        const promptTemplate = document.getElementById('ai-prompt').value;
        const btnText = btnAiGen.innerHTML;
        btnAiGen.disabled = true;

        let successCount = 0;
        let processedCount = 0;
        let consecutiveFailures = 0;
        const maxConsecutiveFailures = 5;

        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (!isChecked) continue;

            // Auto-skip filled cards if requested
            if (skipExisting && isCardGenerated(card)) {
                console.log(`Bỏ qua video đã có sẵn nội dung: ${videos[i].filename}`);
                if (card) card.style.borderColor = "var(--success)";
                successCount++;
                continue;
            }

            processedCount++;
            
            // Apply delay between requests (skipping first processed card)
            if (processedCount > 1) {
                btnAiGen.textContent = `⏳ Giãn cách chống nghẽn API (${processedCount - 1}/${activeCount})...`;
                await new Promise(resolve => setTimeout(resolve, 5000));
            }

            let attempt = 0;
            const maxAttempts = 3;
            let success = false;

            while (attempt < maxAttempts && !success) {
                attempt++;
                btnAiGen.textContent = `⏳ Đang gọi AI (${processedCount}/${activeCount}) - Thử lần ${attempt}...`;
                if (card) card.style.borderColor = "var(--primary)";

                try {
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), 60000); // 60s timeout limit

                    const res = await fetch('/api/generate-content', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ videos: [videos[i]], prompt: promptTemplate }),
                        signal: controller.signal
                    });
                    clearTimeout(timeoutId);
                    
                    const data = await res.json();
                    
                    if (data.success && data.results.length > 0) {
                        const resData = data.results[0];
                        if (card) {
                            card.querySelector('.yt-title').value = resData.youtube?.title || '';
                            card.querySelector('.yt-desc').value = resData.youtube?.description || '';
                            card.querySelector('.tt-desc').value = resData.tiktok?.description || '';
                            card.querySelector('.fb-desc').value = resData.facebook?.description || '';
                            card.querySelector('.ig-desc').value = resData.instagram?.description || '';
                            card.querySelector('.x-desc').value = resData.x?.description || '';
                            card.querySelector('.th-desc').value = resData.threads?.description || '';
                            card.style.borderColor = "var(--success)";
                        }
                        successCount++;
                        success = true;
                        consecutiveFailures = 0; // Reset consecutive failures count
                    } else {
                        throw new Error(data.error || 'API trả về kết quả lỗi');
                    }
                } catch (e) {
                    console.error(`Lỗi lần thử ${attempt} cho video ${videos[i].filename}:`, e);
                    if (attempt < maxAttempts) {
                        btnAiGen.textContent = `⏳ Treo/Lỗi API. Tự động thử lại sau 10 giây...`;
                        await new Promise(resolve => setTimeout(resolve, 10000));
                    } else {
                        // All attempts for this video failed
                        if (card) card.style.borderColor = "red";
                        consecutiveFailures++;

                        if (consecutiveFailures >= maxConsecutiveFailures) {
                            btnAiGen.innerHTML = btnText;
                            btnAiGen.disabled = false;
                            await showCustomAlert("Lỗi Nghiêm Trọng", `Đã xảy ra lỗi liên tiếp ${maxConsecutiveFailures} video.\n\nTiến trình bị tạm dừng để kiểm tra mạng/API key.`);
                            return;
                        }

                        // Cooling period to let API recover, then proceed to next video automatically (unattended recovery)
                        btnAiGen.textContent = `⚠️ Lỗi video. Tự động chuyển video tiếp theo sau 30 giây...`;
                        await new Promise(resolve => setTimeout(resolve, 30000));
                    }
                }
            }
        }

        btnAiGen.textContent = `✅ Hoàn tất AI (${successCount}/${activeCount})`;
        setTimeout(() => {
            btnAiGen.innerHTML = btnText;
            btnAiGen.disabled = false;
        }, 3000);
    });

    function renderVideos() {
        videoList.innerHTML = '';
        videos.forEach((vid, index) => {
            const card = document.createElement('div');
            card.className = 'video-card';
            card.id = `video-card-${index}`;
            card.innerHTML = `
                <div class="card-header">
                    <div class="card-header-left" style="display: flex; align-items: center; gap: 8px;">
                        <input type="checkbox" class="video-select-checkbox" checked data-index="${index}" style="width: 18px; height: 18px; cursor: pointer; margin: 0;">
                        <div class="file-name">🎬 ${vid.filename}</div>
                    </div>
                    <div class="schedule-time">
                        <input type="datetime-local" class="time-input" data-index="${index}">
                    </div>
                </div>
                <div class="card-body">
                    <div class="form-group">
                        <label>Kịch bản (từ danh_sach_video.xlsx):</label>
                        <textarea class="script-input" rows="3" placeholder="Kịch bản video..." readonly style="background: rgba(0,0,0,0.2)">${vid.script || ''}</textarea>
                    </div>
                    
                    <div class="platform-content-grid">
                        <div class="form-group">
                            <label>YouTube (Title & Desc):</label>
                            <input type="text" class="yt-title" placeholder="YouTube Title...">
                            <textarea class="yt-desc" rows="2" placeholder="YouTube Desc..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>TikTok (Desc):</label>
                            <textarea class="tt-desc" rows="2" placeholder="TikTok Desc..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>Meta (FB / IG):</label>
                            <textarea class="fb-desc" rows="2" placeholder="Facebook Desc..."></textarea>
                            <textarea class="ig-desc" rows="2" placeholder="Instagram Desc..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>X & Threads:</label>
                            <textarea class="x-desc" rows="2" placeholder="X (Twitter) Desc..."></textarea>
                            <textarea class="th-desc" rows="2" placeholder="Threads Desc..."></textarea>
                        </div>
                    </div>

                    <div class="form-group">
                        <label>Đăng lên các nền tảng:</label>
                        <div class="platforms-group" data-index="${index}">
                            <label class="checkbox-label"><input type="checkbox" value="youtube" checked> YouTube</label>
                            <label class="checkbox-label"><input type="checkbox" value="tiktok" checked> TikTok</label>
                            <label class="checkbox-label"><input type="checkbox" value="meta" checked> Meta (FB/IG)</label>
                            <label class="checkbox-label"><input type="checkbox" value="x" checked> X (Twitter)</label>
                            <label class="checkbox-label"><input type="checkbox" value="threads" checked> Threads</label>
                        </div>
                    </div>
                </div>
            `;
            videoList.appendChild(card);
        });
    }

    function applySchedule() {
        if (videos.length === 0) return;
        
        const startStr = document.getElementById('start-time').value;
        if (!startStr) return;
        
        const startDate = new Date(startStr);
        const intervalDays = parseInt(document.getElementById('interval-days').value) || 1;

        const timeInputs = document.querySelectorAll('.time-input');
        timeInputs.forEach((input, index) => {
            const targetDate = new Date(startDate);
            targetDate.setDate(targetDate.getDate() + (index * intervalDays));
            
            const tzoffset = targetDate.getTimezoneOffset() * 60000;
            const localISOTime = (new Date(targetDate - tzoffset)).toISOString().slice(0, 16);
            input.value = localISOTime;
        });
    }
    
    // Add event listener to start date or interval to auto-recalculate
    document.getElementById('start-time').addEventListener('change', applySchedule);
    document.getElementById('interval-days').addEventListener('change', applySchedule);

    // Removed old btn-start-batch listener to prevent duplicate API calls
    function getCheckedPlatformsForAuto(card) {
        return Array.from(card.querySelectorAll('.platforms-group input[type="checkbox"]:checked')).map(cb => cb.value);
    }

    function getMissingFieldsForAuto(card, platforms) {
        const missing = [];
        if (platforms.includes('youtube')) {
            if (!card.querySelector('.yt-title').value.trim()) missing.push('YouTube title');
            if (!card.querySelector('.yt-desc').value.trim()) missing.push('YouTube description');
        }
        if (platforms.includes('tiktok') && !card.querySelector('.tt-desc').value.trim()) missing.push('TikTok description');
        if (platforms.includes('meta')) {
            if (!card.querySelector('.fb-desc').value.trim()) missing.push('Facebook description');
            if (!card.querySelector('.ig-desc').value.trim()) missing.push('Instagram description');
        }
        if (platforms.includes('x') && !card.querySelector('.x-desc').value.trim()) missing.push('X description');
        if (platforms.includes('threads') && !card.querySelector('.th-desc').value.trim()) missing.push('Threads description');
        return missing;
    }

    function fillEmptyContentForAuto(card, data) {
        if (!card.querySelector('.yt-title').value.trim()) card.querySelector('.yt-title').value = data.youtube?.title || '';
        if (!card.querySelector('.yt-desc').value.trim()) card.querySelector('.yt-desc').value = data.youtube?.description || '';
        if (!card.querySelector('.tt-desc').value.trim()) card.querySelector('.tt-desc').value = data.tiktok?.description || '';
        if (!card.querySelector('.fb-desc').value.trim()) card.querySelector('.fb-desc').value = data.facebook?.description || '';
        if (!card.querySelector('.ig-desc').value.trim()) card.querySelector('.ig-desc').value = data.instagram?.description || '';
        if (!card.querySelector('.x-desc').value.trim()) card.querySelector('.x-desc').value = data.x?.description || '';
        if (!card.querySelector('.th-desc').value.trim()) card.querySelector('.th-desc').value = data.threads?.description || '';
    }

    async function generateMissingContentForAuto(video, card, promptTemplate) {
        const res = await fetch('/api/generate-content', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ videos: [video], prompt: promptTemplate })
        });
        const data = await res.json();
        if (!data.success || !data.results || data.results.length === 0) {
            throw new Error(data.error || 'AI không trả về nội dung hợp lệ.');
        }
        fillEmptyContentForAuto(card, data.results[0]);
    }

    async function waitForBatchReset(btnStart, oldText) {
        btnStart.disabled = true;

        while (true) {
            await new Promise(resolve => setTimeout(resolve, 5000));

            try {
                const statusRes = await fetch('/api/batch-status');
                const statusData = await statusRes.json();
                const status = statusData.status || 'idle';

                if (status === 'running') {
                    btnStart.innerHTML = '<span class="spinner"></span> Đang chạy chuỗi hẹn lịch...';
                    continue;
                }

                btnStart.disabled = false;
                btnStart.innerHTML = oldText;

                if (status === 'completed') {
                    await showCustomAlert("Hoàn tất", "Chuỗi hẹn lịch đã hoàn tất. Hệ thống đã trở về trạng thái ban đầu.");
                } else if (status === 'failed') {
                    await showCustomAlert("Có lỗi", statusData.message || "Chuỗi hẹn lịch bị lỗi. Nút đã được reset để bạn có thể chạy lại.");
                }
                return;
            } catch (e) {
                console.error("Lỗi kiểm tra trạng thái batch:", e);
                btnStart.innerHTML = '<span class="spinner"></span> Đang chạy, chờ server phản hồi...';
            }
        }
    }

    document.getElementById('btn-start-batch').addEventListener('click', async (event) => {
        event.preventDefault();
        event.stopImmediatePropagation();

        if (videos.length === 0) {
            await showCustomAlert("Thông báo", "Vui lòng quét video trước!");
            return;
        }

        let activeCount = 0;
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (isChecked) activeCount++;
        }
        if (activeCount === 0) {
            await showCustomAlert("Thông báo", "Vui lòng chọn ít nhất 1 video để tiến hành lên lịch!");
            return;
        }

        const profileSelect = document.getElementById('profile-select');
        const selectedProfile = profileSelect.value;
        const selectedProfileText = profileSelect.options[profileSelect.selectedIndex].text;

        const warning = [
            `Nút này sẽ bắt đầu quy trình tự động trên Profile: [${selectedProfileText}]`,
            "1. Kiểm tra các nền tảng đã chọn của các video được chọn.",
            "2. Nếu nền tảng chưa có tiêu đề/mô tả, hệ thống sẽ gọi AI viết bổ sung.",
            "3. Sau đó chương trình sẽ tự động chạy đặt lịch/đăng bài trên Chrome.",
            "",
            "Hãy chắc chắn Chrome profile này đã đăng nhập đầy đủ các nền tảng.",
            "Tiếp tục chạy tự động?"
        ].join("\n");
        
        const confirmed = await showCustomConfirm("Xác nhận chạy tự động", warning);
        if (!confirmed) return;

        const btnStart = document.getElementById('btn-start-batch');
        const oldText = btnStart.innerHTML;
        const promptTemplate = document.getElementById('ai-prompt').value;
        const payload = [];
        const minTimeMs = Date.now() + (61 * 60 * 1000);

        btnStart.disabled = true;
        btnStart.innerHTML = '<span class="spinner"></span> Đang xử lý...';
        
        try {
            for (let i = 0; i < videos.length; i++) {
                const card = document.getElementById(`video-card-${i}`);
                const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
                if (!isChecked) continue;

                const timeVal = card.querySelector('.time-input').value;
                if (!timeVal) {
                    await showCustomAlert("Thiếu thông tin", `Vui lòng chọn ngày giờ đăng cho video "${videos[i].filename}"!`);
                    btnStart.disabled = false;
                    btnStart.innerHTML = oldText;
                    return;
                }
                if (new Date(timeVal).getTime() < minTimeMs) {
                    await showCustomAlert("Lỗi thời gian", `Lỗi ở video "${videos[i].filename}":\nThời gian hẹn lịch phải sau ít nhất 1 tiếng kể từ hiện tại.`);
                    btnStart.disabled = false;
                    btnStart.innerHTML = oldText;
                    return;
                }

                const platforms = getCheckedPlatformsForAuto(card);
                const missing = getMissingFieldsForAuto(card, platforms);
                if (missing.length > 0) {
                    card.style.borderColor = "var(--primary)";
                }

                payload.push({
                    filename: videos[i].filename,
                    schedule_time: timeVal.replace('T', ' '),
                    content: {
                        youtube: {
                            title: card.querySelector('.yt-title').value,
                            description: card.querySelector('.yt-desc').value
                        },
                        tiktok: {
                            title: '',
                            description: card.querySelector('.tt-desc').value
                        },
                        facebook: {
                            title: '',
                            description: card.querySelector('.fb-desc').value
                        },
                        instagram: {
                            title: '',
                            description: card.querySelector('.ig-desc').value
                        },
                        x: {
                            title: '',
                            description: card.querySelector('.x-desc').value
                        },
                        threads: {
                            title: '',
                            description: card.querySelector('.th-desc').value
                        }
                    },
                    platforms: platforms
                });
            }

            const autoShutdown = document.getElementById('auto-shutdown-checkbox')?.checked || false;
            btnStart.innerHTML = '<span class="spinner"></span> Đang gửi smart batch...';
            const res = await fetch('/api/start-smart-batch', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ batch: payload, prompt: promptTemplate, click_post: true, profile: selectedProfile, auto_shutdown: autoShutdown })
            });
            const data = await res.json();
            if (data.success) {
                await showCustomAlert("Khởi chạy thành công", "Tiến trình đã khởi chạy trên Terminal. Server sẽ tự viết mô tả còn thiếu rồi tự chạy batch.");
                btnStart.innerHTML = '<span class="spinner"></span> Đang chạy chuỗi hẹn lịch...';
                await waitForBatchReset(btnStart, oldText);
            } else {
                await showCustomAlert("Lỗi", "Lỗi: " + data.error);
                btnStart.disabled = false;
                btnStart.innerHTML = oldText;
            }
        } catch (e) {
            console.error(e);
            await showCustomAlert("Lỗi Hệ Thống", "Lỗi trong quá trình tự động viết mô tả hoặc gửi batch: " + e.message);
            btnStart.disabled = false;
            btnStart.innerHTML = oldText;
        }
    }, true);

    document.getElementById('btn-setup-profile').addEventListener('click', async () => {
        const profileSelect = document.getElementById('profile-select');
        const selectedProfile = profileSelect.value;
        const selectedProfileText = profileSelect.options[profileSelect.selectedIndex].text;
        
        const confirmed = await showCustomConfirm(
            "Đăng nhập & Thiết lập Kênh",
            `Hệ thống sẽ mở một cửa sổ Chrome mới để đăng nhập tài khoản cho Profile: [${selectedProfileText}].\n\nHãy đăng nhập thủ công các nền tảng mong muốn rồi TỰ TAY ĐÓNG cửa sổ Chrome đó để hoàn tất.\n\nTiến hành mở trình duyệt?`
        );
        if (!confirmed) return;
        
        const btnSetup = document.getElementById('btn-setup-profile');
        const oldHtml = btnSetup.innerHTML;
        btnSetup.disabled = true;
        btnSetup.innerHTML = '<span class="spinner"></span> Đang thiết lập...';
        btnSetup.style.background = 'var(--secondary-hover)';
        
        try {
            const res = await fetch('/api/setup-profile', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profile: selectedProfile })
            });
            const data = await res.json();
            if (data.success) {
                btnSetup.innerHTML = '✅ Đã thiết lập';
                btnSetup.style.background = 'var(--success)';
                btnSetup.style.boxShadow = '0 0 10px rgba(16, 185, 129, 0.4)';
                await showCustomAlert("Hoàn tất", `Đã lưu trạng thái đăng nhập thành công cho Profile [${selectedProfileText}]!`);
            } else {
                await showCustomAlert("Lỗi", "Không thể hoàn tất thiết lập: " + data.error);
                btnSetup.innerHTML = oldHtml;
                btnSetup.style.background = '';
                btnSetup.style.boxShadow = '';
            }
        } catch (e) {
            console.error(e);
            await showCustomAlert("Lỗi", "Có lỗi xảy ra: " + e.message);
            btnSetup.innerHTML = oldHtml;
            btnSetup.style.background = '';
            btnSetup.style.boxShadow = '';
        } finally {
            btnSetup.disabled = false;
            // Restore button styling after 4 seconds
            setTimeout(() => {
                btnSetup.innerHTML = oldHtml;
                btnSetup.style.background = '';
                btnSetup.style.boxShadow = '';
            }, 4000);
        }
    });
});
