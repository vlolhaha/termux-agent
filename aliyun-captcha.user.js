// ==UserScript==
// @name         Aliyun Captcha Solver (Canvas + DOM)
// @namespace    https://github.com/termux-agent
// @version      1.0.0
// @description  Tự giải Aliyun slide captcha. Không cần sharp / Playwright.
// @match        *://*/*
// @grant        GM_xmlhttpRequest
// @run-at       document-idle
// ==/UserScript==

(function () {
    'use strict';

    // ============================================================
    // CONFIG
    // ============================================================
    const CFG = {
        maxAttempts: 3,
        offsetBias: 0,
        nonlinear: true,
        powDelay: 2500,
        logPrefix: '[aliyun-solver]'
    };

    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const log = (...a) => console.log(CFG.logPrefix, ...a);

    // ============================================================
    // HELPERS — morphology cho mask
    // ============================================================
    function erode(mask, w, h, iter) {
        let m = mask;
        for (let k = 0; k < iter; k++) {
            const n = new Uint8Array(w * h);
            for (let y = 1; y < h - 1; y++) {
                for (let x = 1; x < w - 1; x++) {
                    const i = y * w + x;
                    if (m[i] && m[i - 1] && m[i + 1] && m[i - w] && m[i + w]) n[i] = 1;
                }
            }
            m = n;
        }
        return m;
    }

    function dilate(mask, w, h, iter) {
        let m = mask;
        for (let k = 0; k < iter; k++) {
            const n = new Uint8Array(w * h);
            for (let y = 0; y < h; y++) {
                for (let x = 0; x < w; x++) {
                    const i = y * w + x;
                    if (!m[i]) continue;
                    n[i] = 1;
                    if (x > 0) n[i - 1] = 1;
                    if (x < w - 1) n[i + 1] = 1;
                    if (y > 0) n[i - w] = 1;
                    if (y < h - 1) n[i + w] = 1;
                }
            }
            m = n;
        }
        return m;
    }

    // ============================================================
    // IMAGE LOADING — thay sharp bằng Canvas
    // ============================================================
    function loadImage(src) {
        return new Promise((resolve, reject) => {
            const img = new Image();
            img.onload = () => resolve(img);
            img.onerror = () => reject(new Error('Không load được ảnh: ' + src));
            img.src = src;
        });
    }

    // Fetch ảnh qua GM_xmlhttpRequest (bypass CORS) rồi tạo blob URL
    function fetchAsBlobUrl(src) {
        return new Promise((resolve, reject) => {
            if (typeof GM_xmlhttpRequest !== 'function') {
                reject(new Error('GM_xmlhttpRequest không khả dụng'));
                return;
            }
            GM_xmlhttpRequest({
                method: 'GET',
                url: src,
                responseType: 'blob',
                onload: res => {
                    if (res.status >= 400) {
                        reject(new Error('HTTP ' + res.status + ' khi fetch ảnh'));
                        return;
                    }
                    resolve(URL.createObjectURL(res.response));
                },
                onerror: () => reject(new Error('GM_xmlhttpRequest lỗi khi fetch ảnh'))
            });
        });
    }

    async function imgToRGBA(src) {
        // Thử trực tiếp trước ( ảnh same-origin hoặc có CORS header )
        let img;
        try {
            img = await loadImage(src);
            const canvas = document.createElement('canvas');
            canvas.width = img.naturalWidth;
            canvas.height = img.naturalHeight;
            const ctx = canvas.getContext('2d', { willReadFrequently: true });
            ctx.drawImage(img, 0, 0);
            return ctx.getImageData(0, 0, canvas.width, canvas.height);
        } catch (e) {
            // getImageData bị chặn bởi CORS hoặc load fail -> fallback qua GM
            log('Ảnh bị chặn CORS, thử GM_xmlhttpRequest...');
        }

        const blobUrl = await fetchAsBlobUrl(src);
        try {
            img = await loadImage(blobUrl);
            const canvas = document.createElement('canvas');
            canvas.width = img.naturalWidth;
            canvas.height = img.naturalHeight;
            const ctx = canvas.getContext('2d', { willReadFrequently: true });
            ctx.drawImage(img, 0, 0);
            return ctx.getImageData(0, 0, canvas.width, canvas.height);
        } finally {
            URL.revokeObjectURL(blobUrl);
        }
    }

    // ============================================================
    // PIECE — đọc shadow image, lấy alpha mask + bbox
    // ============================================================
    async function analyzePiece(shadowSrc) {
        const { data, width, height } = await imgToRGBA(shadowSrc);
        const mask = new Uint8Array(width * height);
        let minX = width, maxX = -1, minY = height, maxY = -1, count = 0, sumX = 0;

        for (let y = 0; y < height; y++) {
            for (let x = 0; x < width; x++) {
                const i = y * width + x;
                if (data[i * 4 + 3] > 200) {
                    mask[i] = 1;
                    count++;
                    sumX += x;
                    if (x < minX) minX = x;
                    if (x > maxX) maxX = x;
                    if (y < minY) minY = y;
                    if (y > maxY) maxY = y;
                }
            }
        }

        if (count < 100 || maxX < 0) throw new Error('Không detect được piece');

        const piece = {
            mask, width, height, count,
            minX, maxX, minY, maxY,
            w: maxX - minX + 1,
            h: maxY - minY + 1,
            centerX: sumX / count
        };
        log(`✓ Piece ${piece.w}x${piece.h} minX=${minX} minY=${minY} count=${count}`);
        return piece;
    }

    // ============================================================
    // GAP — mask của piece trượt trên back image
    // ============================================================
    async function detectGap(backSrc, piece) {
        const { data, width, height } = await imgToRGBA(backSrc);

        const gray = new Float32Array(width * height);
        const sat = new Float32Array(width * height);
        for (let i = 0; i < width * height; i++) {
            const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2];
            gray[i] = 0.299 * r + 0.587 * g + 0.114 * b;
            sat[i] = Math.max(r, g, b) - Math.min(r, g, b);
        }

        const yScale = height / piece.height;
        const erodeBy = Math.max(3, Math.round(Math.min(piece.w, piece.h) * 0.1));

        const insideMask = erode(piece.mask, piece.width, piece.height, erodeBy);
        const ringOuter = dilate(piece.mask, piece.width, piece.height, erodeBy + 5);
        const ringInner = dilate(piece.mask, piece.width, piece.height, erodeBy - 1);
        const ringMask = new Uint8Array(piece.width * piece.height);
        for (let i = 0; i < ringMask.length; i++) {
            ringMask[i] = ringOuter[i] && !ringInner[i] ? 1 : 0;
        }

        const inside = [];
        const ring = [];
        for (let y = 0; y < piece.height; y++) {
            const by = Math.round(y * yScale);
            if (by < 0 || by >= height) continue;
            for (let x = 0; x < piece.width; x++) {
                const i = y * piece.width + x;
                if (insideMask[i]) inside.push([x, by]);
                else if (ringMask[i]) ring.push([x, by]);
            }
        }
        if (inside.length < 200) throw new Error('Piece mask quá nhỏ');

        let best = null;
        const xStart = Math.max(1, Math.round(width * 0.12));
        const xEnd = width - piece.w - 1;

        for (let dx = xStart; dx <= xEnd; dx++) {
            let is = 0, is2 = 0, ss = 0, rs = 0, rn = 0;

            for (let k = 0; k < inside.length; k++) {
                const [px, py] = inside[k];
                const x = dx + px;
                if (x < 0 || x >= width) continue; // tránh đọc sang dòng kế
                const idx = py * width + x;
                const g = gray[idx];
                is += g;
                is2 += g * g;
                ss += sat[idx];
            }
            for (let k = 0; k < ring.length; k++) {
                const [px, py] = ring[k];
                const x = dx + px;
                if (x < 0 || x >= width) continue;
                rs += gray[py * width + x];
                rn++;
            }
            if (!rn) continue;

            const n = inside.length;
            const im = is / n;
            const std = Math.sqrt(Math.max(0, is2 / n - im * im));
            const rm = rs / rn;
            const sm = ss / n;

            // Gap khác biệt rõ với xung quanh (sáng HOẶC tối), ít texture, ít bão hoà màu.
            const score = Math.abs(im - rm) - 1.2 * std - 0.3 * sm;
            if (!best || score > best.score) {
                best = { dx, score, insideMean: im, outsideMean: rm, std, sat: sm };
            }
        }

        if (!best) throw new Error('Không detect được gap');
        // Aliyun có 2 variant: gap sáng hơn (lớp phủ trắng) hoặc tối hơn nền.
        best.polarity = best.insideMean >= best.outsideMean ? 'light' : 'dark';
        if (Math.abs(best.insideMean - best.outsideMean) < 8) {
            throw new Error(`Gap không đủ tương phản (in=${best.insideMean.toFixed(0)} out=${best.outsideMean.toFixed(0)})`);
        }

        const gap = {
            dx: best.dx,
            minX: best.dx + piece.minX,
            maxX: best.dx + piece.maxX,
            minY: piece.minY,
            maxY: piece.maxY,
            w: piece.w,
            h: piece.h,
            backWidth: width,
            backHeight: height,
            score: best.score
        };

        log(`✓ Gap x=${gap.minX} (dx=${gap.dx}) [${best.polarity}] score=${best.score.toFixed(1)} ` +
            `in=${best.insideMean.toFixed(0)} out=${best.outsideMean.toFixed(0)} std=${best.std.toFixed(0)}`);
        return gap;
    }

    // ============================================================
    // TRAJECTORY human-like
    // ============================================================
    function generateTrajectory(distance) {
        const track = [];
        let t = 0;

        const accel = 5 + Math.floor(Math.random() * 4);
        for (let i = 1; i <= accel; i++) {
            const p = i / accel;
            const x = distance * 0.6 * (1 - Math.pow(1 - p, 3));
            t += 15 + Math.random() * 12;
            track.push({ x: Math.round(x), y: Math.round((Math.random() - 0.5) * 2), t });
        }

        const decel = 4 + Math.floor(Math.random() * 3);
        const startX = distance * 0.6;
        for (let i = 1; i <= decel; i++) {
            const p = i / decel;
            const x = startX + distance * 0.4 * p;
            t += 30 + Math.random() * 25;
            track.push({ x: Math.round(x), y: Math.round((Math.random() - 0.5) * 3), t });
        }

        for (let i = 0; i < 2 + Math.floor(Math.random() * 2); i++) {
            const x = distance + (Math.random() - 0.5) * 4;
            t += 40 + Math.random() * 30;
            track.push({ x: Math.round(x), y: Math.round((Math.random() - 0.5) * 2), t });
        }

        track.push({ x: distance, y: 0, t: t + 60 });
        return track;
    }

    // ============================================================
    // REPLAY — thay page.mouse bằng DOM PointerEvent
    // ============================================================
    function dispatchPointer(target, type, x, y, extra = {}) {
        const init = {
            bubbles: true,
            cancelable: true,
            composed: true,
            clientX: x,
            clientY: y,
            screenX: x,
            screenY: y,
            pointerId: 1,
            pointerType: 'mouse',
            isPrimary: true,
            button: 0,
            buttons: type === 'pointerup' ? 0 : 1,
            ...extra
        };
        const ev = typeof PointerEvent === 'function'
            ? new PointerEvent(type, init)
            : new MouseEvent(type.replace('pointer', 'mouse'), init);
        target.dispatchEvent(ev);
    }

    async function replay(slider, startX, startY, track) {
        log(`Replay ${track.length} điểm / ${track[track.length - 1].t}ms`);

        dispatchPointer(slider, 'pointermove', startX, startY, { buttons: 0 });
        await sleep(100 + Math.random() * 80);
        dispatchPointer(slider, 'pointerdown', startX, startY);
        await sleep(80 + Math.random() * 50);

        const tStart = Date.now();
        const doc = document.documentElement;
        for (const p of track) {
            const wait = p.t - (Date.now() - tStart);
            if (wait > 0) await sleep(wait);
            const x = startX + p.x;
            const y = startY + p.y;
            // dispatch lên document để bắt cả drag ra ngoài slider
            dispatchPointer(doc, 'pointermove', x, y);
            // một số bản Aliyun dùng mousemove thay vì pointermove
            doc.dispatchEvent(new MouseEvent('mousemove', {
                bubbles: true, cancelable: true,
                clientX: x, clientY: y, buttons: 1
            }));
        }
        await sleep(80 + Math.random() * 120);
        dispatchPointer(doc, 'pointerup', startX + track[track.length - 1].x, startY, { buttons: 0 });
        doc.dispatchEvent(new MouseEvent('mouseup', {
            bubbles: true, cancelable: true,
            clientX: startX + track[track.length - 1].x, clientY: startY, buttons: 0
        }));
    }

    // ============================================================
    // FIND SLIDER + GEOMETRY
    // ============================================================
    function findSlider() {
        const q = sel => document.querySelector(sel);
        const slider = q('#aliyunCaptcha-sliding-slider') ||
            q('.aliyunCaptcha-sliding-slider') ||
            q('[class*="slider-move"]') ||
            q('.captcha-slider-btn') ||
            q('[class*="slider-btn"]');
        if (!slider || slider.offsetParent === null) return null;

        const img = q('#aliyunCaptcha-img');
        const puzzle = q('#aliyunCaptcha-puzzle');
        const body = q('#aliyunCaptcha-sliding-body');
        const sRect = slider.getBoundingClientRect();
        const iRect = img ? img.getBoundingClientRect() : null;
        const pRect = puzzle ? puzzle.getBoundingClientRect() : null;
        const bRect = body ? body.getBoundingClientRect() : null;

        const info = {
            slider,
            sliderX: sRect.x + sRect.width / 2,
            sliderY: sRect.y + sRect.height / 2,
            sliderWidth: sRect.width,
            sliderHeight: sRect.height,
            trackWidth: bRect ? bRect.width - sRect.width : null,
            imgWidth: iRect ? iRect.width : null,
            imgHeight: iRect ? iRect.height : null,
            puzzleWidth: pRect ? pRect.width : null,
            puzzleHeight: pRect ? pRect.height : null
        };
        log(`Slider @ (${Math.round(info.sliderX)},${Math.round(info.sliderY)}) ` +
            `track=${info.trackWidth ? Math.round(info.trackWidth) : '?'}px img=${info.imgWidth ? Math.round(info.imgWidth) : '?'}px`);
        return info;
    }

    // ============================================================
    // FIND IMAGE URLS
    // ============================================================
    function findImageUrls() {
        const q = sel => document.querySelector(sel);

        // Thử lấy src từ <img> hoặc từ background-image (CSS)
        const srcOf = el => {
            if (!el) return null;
            if (el.tagName === 'IMG') return el.currentSrc || el.src || el.getAttribute('src');
            const bg = getComputedStyle(el).backgroundImage;
            const m = bg && bg.match(/url\(["']?([^"')]+)["']?\)/);
            return m ? m[1] : null;
        };

        const backSelectors = [
            '#aliyunCaptcha-img', '#aliyunCaptcha-sliding-body img',
            '[class*="captcha-bg"]', '[class*="captcha-back"]',
            '[class*="sliding-body"] img', 'img[src*="captcha"]'
        ];
        const shadowSelectors = [
            '#aliyunCaptcha-puzzle', '#aliyunCaptcha-sliding-puzzle',
            '[class*="puzzle"]', '[class*="slice"]', 'img[src*="puzzle"]'
        ];

        let backSrc = null, shadowSrc = null;
        for (const sel of backSelectors) {
            backSrc = srcOf(q(sel));
            if (backSrc) break;
        }
        for (const sel of shadowSelectors) {
            shadowSrc = srcOf(q(sel));
            if (shadowSrc) break;
        }

        // Fallback quét tất cả img, phân loại theo kích thước / tên
        if (!backSrc || !shadowSrc) {
            const imgs = Array.from(document.querySelectorAll('img'));
            for (const el of imgs) {
                const src = el.currentSrc || el.src || '';
                if (!src) continue;
                const r = el.getBoundingClientRect();
                if (!backSrc && r.width >= 200 && r.height >= 100) backSrc = src;
                if (!shadowSrc && /puzzle|slice|shadow|piece/i.test(src + el.className)) shadowSrc = src;
            }
        }

        if (!backSrc || !shadowSrc) return null;
        return { backSrc, shadowSrc };
    }

    // ============================================================
    // CHECK RESULT
    // ============================================================
    function checkResult() {
        const popup = document.querySelector(
            '#aliyunCaptcha-window-popup, #aliyunCaptcha-window-embed, #aliyunCaptcha-window-float'
        );
        const body = document.querySelector('#aliyunCaptcha-sliding-body');
        const otp = document.querySelector('input[type="number"][maxlength="1"]');
        const errEl = document.querySelector(
            '.aliyunCaptcha-error, [class*="captcha-error"], #aliyunCaptcha-sliding-body.fail'
        );

        // Chỉ coi là "ẩn" khi popup THỰC SỰ tồn tại rồi mới ẩn.
        const popupHidden = popup
            ? getComputedStyle(popup).display === 'none' || /hidden/i.test(popup.className || '')
            : false;

        return {
            popupHidden,
            verified: !!body?.classList.contains('verified'),
            failed: !!body?.classList.contains('fail'),
            otpVisible: !!otp,
            error: errEl?.innerText?.trim() || null
        };
    }

    // ============================================================
    // REFRESH CAPTCHA
    // ============================================================
    async function refreshCaptcha(prevBackSrc, prevShadowSrc) {
        const btn = document.querySelector('#aliyunCaptcha-btn-refresh') ||
            document.querySelector('[aria-label*="刷新"]') ||
            document.querySelector('[class*="refresh"]') ||
            document.querySelector('[class*="reload"]');
        if (!btn) {
            log('Không tìm thấy nút refresh captcha');
            return false;
        }
        btn.click();
        log('Refresh captcha...');

        const start = Date.now();
        while (Date.now() - start < 20000) {
            await sleep(500);
            const urls = findImageUrls();
            if (urls && (urls.backSrc !== prevBackSrc || urls.shadowSrc !== prevShadowSrc)) {
                await sleep(800);
                return true;
            }
        }
        log('Không nhận được ảnh captcha mới');
        return false;
    }

    // ============================================================
    // MAIN
    // ============================================================
    let running = false;

    async function solveAliyunPuzzle(options = {}) {
        if (running) {
            log('Đang chạy rồi, bỏ qua lần gọi này');
            return { success: false, reason: 'already running' };
        }
        running = true;
        const { maxAttempts = CFG.maxAttempts, offsetBias = CFG.offsetBias,
            nonlinear = CFG.nonlinear, powDelay = CFG.powDelay } = options;

        try {
            for (let attempt = 1; attempt <= maxAttempts; attempt++) {
                log(`\nGiải captcha lần ${attempt}/${maxAttempts}`);

                if (powDelay > 0) {
                    log(`Chờ ${Math.round(powDelay / 1000)}s cho POW/risk engine...`);
                    await sleep(powDelay);
                    for (let i = 0; i < 6; i++) {
                        document.dispatchEvent(new MouseEvent('mousemove', {
                            bubbles: true,
                            clientX: Math.round(innerWidth * (0.15 + Math.random() * 0.6)),
                            clientY: Math.round(innerHeight * (0.15 + Math.random() * 0.5))
                        }));
                        await sleep(80 + Math.random() * 120);
                    }
                }

                try {
                    const urls = findImageUrls();
                    if (!urls) throw new Error('Không tìm thấy ảnh captcha trong DOM');

                    const piece = await analyzePiece(urls.shadowSrc);
                    const gap = await detectGap(urls.backSrc, piece);
                    const slider = findSlider();
                    if (!slider) throw new Error('Không tìm thấy slider');

                    const backScale = slider.imgWidth ? slider.imgWidth / gap.backWidth : 1;
                    const pieceScale = slider.puzzleWidth ? slider.puzzleWidth / piece.width : 1;
                    const pieceCenter = (piece.minX + piece.maxX) / 2;
                    const gapCenter = gap.dx + pieceCenter;

                    let pieceTarget = gapCenter * backScale - pieceCenter * pieceScale + offsetBias;

                    let distance = pieceTarget;
                    const maxD = Number.isFinite(slider.trackWidth) ? slider.trackWidth : 260;
                    if (nonlinear && maxD > 0) {
                        const k = maxD / 12;
                        const pt = Math.max(0, Math.min(pieceTarget, maxD));
                        distance = (-k + Math.sqrt(k * k + 4 * pt * (maxD + k))) / 2;
                        const predicted = distance * (distance + k) / (maxD + k);
                        log(`Piece target=${pt.toFixed(1)}px -> slider=${distance.toFixed(1)}px (predicted piece=${predicted.toFixed(1)}px)`);
                    } else if (Number.isFinite(slider.trackWidth)) {
                        distance = Math.max(0, Math.min(distance, slider.trackWidth));
                    }
                    distance = Math.round(distance);

                    log(`Offset: ${distance}px (gapCenter=${gapCenter.toFixed(1)}, scale=${backScale.toFixed(4)})`);

                    const track = generateTrajectory(distance);
                    await replay(slider.slider, slider.sliderX, slider.sliderY, track);

                    log('Chờ verify...');
                    await sleep(3000);

                    const result = checkResult();
                    if (result.verified || result.popupHidden || result.otpVisible) {
                        log('CAPTCHA PASSED!');
                        return { success: true, offset: distance, attempt };
                    }

                    log(`Chưa pass${result.error ? ': ' + result.error : ''}`);

                    if (attempt < maxAttempts) {
                        const urls = findImageUrls();
                        const refreshed = await refreshCaptcha(urls.backSrc, urls.shadowSrc);
                        if (!refreshed) await sleep(2000);
                    }
                } catch (e) {
                    log('Lỗi: ' + e.message);
                    if (attempt === maxAttempts) throw e;
                    const urls = findImageUrls();
                    const refreshed = urls ? await refreshCaptcha(urls.backSrc, urls.shadowSrc) : false;
                    if (!refreshed) await sleep(2000);
                }
            }
            return { success: false, reason: 'max attempts' };
        } finally {
            running = false;
        }
    }

    // Expose ra global để gọi từ console: solveAliyunPuzzle()
    window.solveAliyunPuzzle = solveAliyunPuzzle;
    log('Đã nạp. Gọi solveAliyunPuzzle() trong console để giải captcha.');
})();
