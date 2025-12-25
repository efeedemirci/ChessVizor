var board = null;
var game = new Chess();
var isGameOver = false;
var selectedSide = 'white';
var isAnalysisMode = false;
var viewedFen = null; 

// Analiz Değişkenleri
var moveHistoryFens = [];
var currentMoveIndex = -1;
var analysisActive = false;

function pieceTheme(piece) {
    return 'https://chessboardjs.com/img/chesspieces/wikipedia/' + piece + '.png';
}

var config = {
  position: 'start',
  showNotation: true,
  draggable: false,
  pieceTheme: pieceTheme
};
board = Chessboard('myBoard', config);

// --- BAŞLATMA VE AYARLAR ---
function setSide(side) {
    selectedSide = side;
    document.querySelectorAll('.toggle-btn').forEach(b => b.classList.remove('selected'));
    document.getElementById(side === 'white' ? 'btn-white' : 'btn-black').classList.add('selected');
}

function toggleTimeInputs() {
    const box = document.getElementById('time-inputs');
    box.style.display = document.getElementById('time-toggle').checked ? 'block' : 'none';
}

function selectTimePreset(min, inc) {
    document.querySelectorAll('.time-btn').forEach(btn => btn.classList.remove('selected'));
    event.currentTarget.classList.add('selected');

    const customBox = document.getElementById('custom-time-wrapper');
    const minInput = document.getElementById('final-time-min');
    const incInput = document.getElementById('final-time-inc');
    const activeInput = document.getElementById('final-time-active');

    if (min === 'inf') {
        activeInput.value = "false";
        customBox.classList.add('hidden');
    } else if (min === 'custom') {
        activeInput.value = "true";
        customBox.classList.remove('hidden');
        updateCustomTime(); 
    } else {
        activeInput.value = "true";
        minInput.value = min;
        incInput.value = inc;
        customBox.classList.add('hidden');
    }
}

// Özel Süre Dinleyicileri
const customMinEl = document.getElementById('custom-min');
const customIncEl = document.getElementById('custom-inc');
if(customMinEl) customMinEl.addEventListener('input', updateCustomTime);
if(customIncEl) customIncEl.addEventListener('input', updateCustomTime);

function updateCustomTime() {
    document.getElementById('final-time-min').value = document.getElementById('custom-min').value;
    document.getElementById('final-time-inc').value = document.getElementById('custom-inc').value;
}

// --- OYUN BAŞLATMA ---
function startGame() {
    // Oyun başlarken pop-up'ları kapat
    closeAllPopups();

    const level = document.getElementById('level-slider').value;
    const side = selectedSide;
    const timeActive = document.getElementById('final-time-active').value === "true"; 
    const min = document.getElementById('final-time-min').value;
    const inc = document.getElementById('final-time-inc').value;

    fetch('/new_game', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            level: level, side: side,
            time_active: timeActive, time_min: min, time_inc: inc
        })
    }).then(r => r.json()).then(data => {
        if(data.status === 'ok') {
            document.getElementById('setup-modal').style.display = 'none';
            document.getElementById('calib-text').innerText = "Kalibrasyon için sırasıyla a8-h8-a1-h1 köşelerine tıkla.";
            
            // UI Sıfırla
            isGameOver = false;
            isAnalysisMode = false;
            analysisActive = false;
            viewedFen = null;
            document.getElementById('analyze-btn').classList.remove('active');
            clearArrow();
            
            // Oyun Modu UI
            document.getElementById('game-controls').style.display = 'flex';
            document.getElementById('analysis-controls').style.display = 'none';
            document.getElementById('eval-container').style.display = 'none';
            
            board.orientation(selectedSide);
            setSideNames();
        }
    });
}

function setSideNames() {
    const topName = document.querySelector('.player-info.top .name');
    const bottomName = document.querySelector('.player-info.bottom .name');
    if (selectedSide === 'black') {
        topName.innerHTML = '<i class="fa-solid fa-robot"></i> Stockfish (Beyaz)';
        bottomName.innerHTML = '<i class="fa-solid fa-user"></i> Siz (Siyah)';
    } else {
        topName.innerHTML = '<i class="fa-solid fa-robot"></i> Stockfish (Siyah)';
        bottomName.innerHTML = '<i class="fa-solid fa-user"></i> Siz (Beyaz)';
    }
}

function openNewGameMenu() {
    isAnalysisMode = false;
    document.getElementById('setup-modal').style.display = 'flex';
}

// --- KALİBRASYON ---
const videoOverlay = document.getElementById('video-overlay');
const videoImg = document.getElementById('video-stream');
if (videoOverlay) {
    videoOverlay.addEventListener('click', function(event) {
        const rect = videoImg.getBoundingClientRect();
        const xRatio = (event.clientX - rect.left) / rect.width;
        const yRatio = (event.clientY - rect.top) / rect.height;
        fetch('/click_coordinates', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({x: xRatio, y: yRatio})
        });
    });
}

// --- ANA DÖNGÜ ---
setInterval(function() {
    if (isAnalysisMode) return;

    fetch('/get_state')
        .then(response => response.json())
        .then(data => {
            if (board.position('fen') !== data.fen) {
                board.position(data.fen);
            }
            
            // Analiz verilerini hazırla
            moveHistoryFens = [];
            if(data.history) {
                // Başlangıç pozisyonunu ekle
                moveHistoryFens.push('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
                data.history.forEach(h => moveHistoryFens.push(h.fen));
            }
            currentMoveIndex = moveHistoryFens.length - 1;

            renderHistory(data.history);
            updateOverlay(data);
            updateTimers(data.timers, data.player_side);
            
            // Skor güncelleme
            updateScoreboard(data.session_score);

            if (data.game_result && !isGameOver) {
                isGameOver = true;
                switchToAnalysisMode();
            }
        });
}, 500);

// --- OYUN SONU -> ANALİZ MODU ---
function switchToAnalysisMode() {
    isAnalysisMode = true; 
    document.getElementById('game-controls').style.display = 'none';
    document.getElementById('analysis-controls').style.display = 'flex';
    document.getElementById('eval-container').style.display = 'block';
    
    if(moveHistoryFens.length > 0) {
        currentMoveIndex = moveHistoryFens.length - 1;
        showAnalysisPosition();
    }
}

// --- ANALİZ GEZİNTİSİ ---
function prevMove() {
    if (currentMoveIndex > 0) {
        currentMoveIndex--;
        showAnalysisPosition();
    }
}

function nextMove() {
    if (currentMoveIndex < moveHistoryFens.length - 1) {
        currentMoveIndex++;
        showAnalysisPosition();
    }
}

function showAnalysisPosition() {
    const fen = moveHistoryFens[currentMoveIndex];
    board.position(fen);
    
    document.querySelectorAll('.move-san').forEach(el => el.classList.remove('active-move'));
    // Tabloda hamle indeksi 0 tabanlıdır ama historyFens'de 0. eleman startpos'tur.
    const moveIndexInTable = currentMoveIndex - 1; 
    const cells = document.querySelectorAll('.move-san');
    if(moveIndexInTable >= 0 && cells[moveIndexInTable]) {
        cells[moveIndexInTable].classList.add('active-move');
    }

    if (analysisActive) {
        fetchAnalysis(fen);
    } else {
        clearArrow();
    }
}

function toggleAnalysis() {
    analysisActive = !analysisActive;
    const btn = document.getElementById('analyze-btn');
    if (analysisActive) {
        btn.classList.add('active');
        showAnalysisPosition();
    } else {
        btn.classList.remove('active');
        clearArrow();
    }
}

function fetchAnalysis(fen) {
    fetch('/analyze_position', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({fen: fen})
    }).then(r => r.json()).then(data => {
        updateEvalBar(data.eval);
        if (data.best_move) drawArrow(data.best_move);
        else clearArrow();
    });
}

// --- OK ÇİZİMİ ---
function drawArrow(uci) {
    const from = uci.substring(0, 2);
    const to = uci.substring(2, 4);
    
    const files = "abcdefgh";
    const ranks = "12345678";
    
    let f1 = files.indexOf(from[0]); 
    let r1 = ranks.indexOf(from[1]); 
    let f2 = files.indexOf(to[0]);
    let r2 = ranks.indexOf(to[1]);
    
    const orientation = board.orientation(); 
    
    if (orientation === 'white') {
        // Beyaz aşağıda: CSS top 0 -> rank 8
        r1 = 7 - r1;
        r2 = 7 - r2;
    } else {
        // Siyah aşağıda: CSS left 0 -> file h (7)
        f1 = 7 - f1;
        f2 = 7 - f2;
        // r1, r2 olduğu gibi kalır
    }

    const sq = 600 / 8; 
    const x1 = f1 * sq + sq/2;
    const y1 = r1 * sq + sq/2;
    const x2 = f2 * sq + sq/2;
    const y2 = r2 * sq + sq/2;

    const svg = document.getElementById('arrow-layer');
    svg.innerHTML = `
        <defs>
            <marker id="arrowhead" markerWidth="5" markerHeight="5" refX="2.5" refY="2.5" orient="auto">
                <polygon points="0 0, 5 2.5, 0 5" fill="#629924" opacity="0.9"/>
            </marker>
        </defs>
        <line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" 
              stroke="#629924" stroke-width="14" opacity="0.6" marker-end="url(#arrowhead)" />
    `;
}

function clearArrow() {
    document.getElementById('arrow-layer').innerHTML = "";
}

// --- SKOR TABLOSU ---
function updateScoreboard(session) {
    if (!session) return;
    
    document.getElementById('score-ai').innerText = session.ai_total;
    document.getElementById('score-human').innerText = session.human_total;
    
    const listAi = document.getElementById('history-ai');
    const listHuman = document.getElementById('history-human');
    
    listAi.innerHTML = "";
    listHuman.innerHTML = "";
    
    session.history.forEach(res => {
        // AI Satırı
        const spanAi = document.createElement('div');
        spanAi.className = "res-badge";
        let txtAi = res.ai === 0.5 ? "½" : res.ai;
        spanAi.innerText = txtAi;
        if (res.ai === 1) spanAi.classList.add('res-win');
        else if (res.ai === 0) spanAi.classList.add('res-loss');
        else spanAi.classList.add('res-draw');
        listAi.appendChild(spanAi);

        // Human Satırı
        const spanHu = document.createElement('div');
        spanHu.className = "res-badge";
        let txtHu = res.human === 0.5 ? "½" : res.human;
        spanHu.innerText = txtHu;
        if (res.human === 1) spanHu.classList.add('res-win');
        else if (res.human === 0) spanHu.classList.add('res-loss');
        else spanHu.classList.add('res-draw');
        listHuman.appendChild(spanHu);
    });
}

// --- POP-UP VE DIŞ TIKLAMA YÖNETİMİ ---
function closeAllPopups() {
    document.querySelectorAll('.confirm-popup').forEach(p => p.style.display = 'none');
}

function togglePopup(id) {
    const el = document.getElementById(id);
    const isHidden = (el.style.display === 'none');
    closeAllPopups();
    if(isHidden) {
        el.style.display = 'flex';
        event.stopPropagation(); // Tıklamanın yayılmasını engelle
    }
}

function toggleConfirm(id) { togglePopup(id); }

// Sayfa genelinde tıklamaları dinle (Pop-up kapatmak için)
document.addEventListener('click', function(event) {
    const isCtrlBtn = event.target.closest('.ctrl-btn');
    const isPopup = event.target.closest('.confirm-popup');
    const isPopupBtn = event.target.closest('.popup-btn-wrapper button');

    if (!isCtrlBtn && !isPopup && !isPopupBtn) {
        closeAllPopups();
    }
});

// --- YARDIMCI FONKSİYONLAR ---
function renderHistory(history) {
    const tbody = document.getElementById('move-table-body');
    if (!tbody) return;
    tbody.innerHTML = "";
    let moveCount = 1;
    for (let i = 0; i < history.length; i += 2) {
        const row = document.createElement('tr');
        const num = document.createElement('td'); num.className="move-num"; num.innerText = moveCount;
        row.appendChild(num);
        
        const w = document.createElement('td'); w.className="move-san"; w.innerText = history[i].san;
        row.appendChild(w);
        
        if (i+1 < history.length) {
            const b = document.createElement('td'); b.className="move-san"; b.innerText = history[i+1].san;
            row.appendChild(b);
        }
        tbody.appendChild(row);
        moveCount++;
    }
    if (!isAnalysisMode) {
        const list = document.querySelector('.history-list');
        if(list) list.scrollTop = list.scrollHeight;
    }
}

function updateOverlay(data) {
    const textDiv = document.getElementById('overlay-text');
    if (textDiv) {
        if (data.overlay_message) {
            textDiv.innerText = data.overlay_message;
            textDiv.style.color = data.overlay_color || "white";
            textDiv.style.display = "block";
        } else textDiv.style.display = "none";
    }
    const rectContainer = document.getElementById('rect-container');
    if (rectContainer) {
        rectContainer.innerHTML = "";
        if (data.mismatch_squares) {
            data.mismatch_squares.forEach(sq => {
                const div = document.createElement('div');
                div.className = "mismatch-rect";
                div.style.top = (sq[0] * 12.5) + "%";
                div.style.left = (sq[1] * 12.5) + "%";
                rectContainer.appendChild(div);
            });
        }
    }
}

function updateEvalBar(val) {
    if(val !== undefined) document.getElementById('eval-bar-fill').style.height = (val * 100) + "%";
}

function formatTime(s) {
    if (s < 0) s = 0;
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m}:${sec < 10 ? '0' : ''}${sec}`;
}

function updateTimers(timers, side) {
    if (!timers.active) {
        document.getElementById('timer-top').innerText = "∞";
        document.getElementById('timer-bottom').innerText = "∞";
        return;
    }
    let myTime = (side === 'white') ? timers.white : timers.black;
    let aiTime = (side === 'white') ? timers.black : timers.white;
    document.getElementById('timer-bottom').innerText = formatTime(myTime);
    document.getElementById('timer-top').innerText = formatTime(aiTime);
}

function resetCalibration() { fetch('/reset_calibration'); }
function undoMove() { if(!isGameOver) fetch('/action/undo'); }
function resignGame() { if(!isGameOver) fetch('/action/resign'); toggleConfirm('resign-popup'); }
function offerDraw() { if(!isGameOver) fetch('/action/draw'); toggleConfirm('draw-popup'); }
function flipBoard() { board.flip(); }
function goToLive() { /* Zaten canlıdayız */ }

// --- TEMA YÖNETİMİ ---
function toggleTheme() {
    const body = document.body;
    const navLogo = document.getElementById('nav-logo');
    const modalLogo = document.getElementById('modal-logo');
    const icon = document.getElementById('theme-icon');
    
    body.classList.toggle('light-theme');
    
    const isLight = body.classList.contains('light-theme');
    
    if (isLight) {
        navLogo.src = '/static/logo_white.png';
        if(modalLogo) modalLogo.src = '/static/logo_white.png';
        icon.classList.remove('fa-sun');
        icon.classList.add('fa-moon');
    } else {
        navLogo.src = '/static/logo_dark.png';
        if(modalLogo) modalLogo.src = '/static/logo_dark.png';
        icon.classList.remove('fa-moon');
        icon.classList.add('fa-sun');
    }
}

// Başlangıç Ayarı
document.addEventListener("DOMContentLoaded", function() {
    const navLogo = document.getElementById('nav-logo');
    const icon = document.getElementById('theme-icon');
    
    if (document.body.classList.contains('light-theme')) {
        navLogo.src = '/static/logo_white.png';
        icon.classList.add('fa-moon');
    } else {
        navLogo.src = '/static/logo_dark.png';
        icon.classList.add('fa-sun');
    }
});

