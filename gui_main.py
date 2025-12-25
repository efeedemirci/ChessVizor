import cv2
import numpy as np
import tensorflow as tf
import chess
import chess.engine
import pyttsx3
import threading
import time
from flask import Flask, render_template, Response, jsonify, request

app = Flask(__name__)

# --- AYARLAR ---
MODEL_PATH = "chess_model.h5" 
STOCKFISH_PATH = "stockfish.exe"
CAMERA_ID = 0
FIXED_WIDTH = 640
FIXED_HEIGHT = 480

class ChessSystem:
    def __init__(self):
        # YENİ SKOR YAPISI: Her maçın sonucunu ayrı ayrı tutacağız
        # history: [{'ai': 1, 'human': 0}, {'ai': 0.5, 'human': 0.5}] gibi
        self.session_score = {'ai_total': 0.0, 'human_total': 0.0, 'history': []}
        self.reset_system(full_reset=True)
        self.load_model()

    def reset_system(self, full_reset=False):
        self.points = []
        self.matrix_perspective = None
        self.calibration_done = False
        
        if full_reset:
            self.board = chess.Board()
            self.game_started = False
            self.game_result = None
            self.skill_level = 1
            self.player_side = 'white'
            self.history_fens = [self.board.fen()]
            
            # Zamanlayıcı
            self.time_control_active = False
            self.time_limit = 0
            self.time_increment = 0
            self.white_time = 0
            self.black_time = 0
            self.last_time_check = 0
            
            # Akış
            self.stable_frames = 0
            self.potential_move = None
            self.REQUIRED_STABLE = 5
            self.last_move_made = None
            
            self.stockfish_thinking = False
            self.waiting_for_human_execution = False 
            self.last_ai_move_san = ""
            
            # Frontend
            self.overlay_message = ""
            self.overlay_color = "white"
            self.mismatch_squares = []
            self.eval_bar = 0.5
            
            if hasattr(self, 'engine') and self.engine:
                try: self.engine.quit()
                except: pass
                self.engine = None

    def load_model(self):
        try:
            self.model = tf.keras.models.load_model(MODEL_PATH)
            print(">> AI Model Yüklendi.")
        except: print(">> HATA: Model yüklenemedi!")

    def start_game_settings(self, level, side, time_min, time_inc, time_active):
        try:
            if hasattr(self, 'engine') and self.engine:
                self.engine.quit()
            self.engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
            sf_skill = int((level - 1) * (20 / 7))
            self.engine.configure({"Skill Level": sf_skill})
            
            self.skill_level = level
            self.player_side = side
            self.game_started = True
            
            self.time_control_active = time_active
            if time_active:
                total_sec = int(time_min) * 60
                self.time_limit = total_sec
                self.time_increment = int(time_inc)
                self.white_time = total_sec
                self.black_time = total_sec
                self.last_time_check = time.time()

            print(f">> Oyun Başladı: {side}, {time_min}+{time_inc}")
            return True
        except Exception as e:
            print(f">> HATA: {e}")
            return False

    def update_timer(self):
        if not self.game_started or self.game_result or not self.time_control_active or not self.calibration_done:
            return

        now = time.time()
        delta = now - self.last_time_check
        self.last_time_check = now

        if self.waiting_for_human_execution:
            return

        if self.board.turn == chess.WHITE:
            self.white_time -= delta
        else:
            self.black_time -= delta

        if self.white_time <= 0:
            self.finalize_game("0-1" if self.player_side == 'black' else "1-0", "Süre doldu.")
        elif self.black_time <= 0:
            self.finalize_game("1-0" if self.player_side == 'white' else "0-1", "Süre doldu.")

    def speak(self, text):
        def run():
            time.sleep(0.2) 
            try:
                engine = pyttsx3.init()
                voices = engine.getProperty('voices')
                for voice in voices:
                    if "turkish" in voice.name.lower() or "tr_tr" in voice.id.lower() or "tur" in voice.name.lower():
                        engine.setProperty('voice', voice.id)
                        break
                engine.setProperty('rate', 145)
                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                pass 
        threading.Thread(target=run).start()

    # --- KRİTİK DÜZELTME: ESKİ SES MANTIĞI BURAYA ENTEGRE EDİLDİ ---
    def sanitize_tts(self, san):
        TR_PIECES = {'N':'At','B':'Fil','R':'Kale','Q':'Vezir','K':'Şah', 'P': 'Piyon'}
        files = {'a':'a','b':'be','c':'ce','d':'de','e':'e','f':'fe','g':'ge','h':'he'}
        ranks = {'1':'bir','2':'iki','3':'üç','4':'dört','5':'beş','6':'altı','7':'yedi','8':'sekiz'}
        
        if san == "O-O": return "Kısa Rok"
        if san == "O-O-O": return "Uzun Rok"
        
        clean_san = san.replace('+','').replace('#','').split('=')[0]
        readable = ""
        
        # Taş ismi (Büyük harf varsa)
        if clean_san[0].isupper(): 
            readable += TR_PIECES.get(clean_san[0], "") + " "
            clean_san = clean_san[1:]
        
        # Alma işlemi (x)
        if 'x' in clean_san: 
            readable += "alır "
            clean_san = clean_san.replace('x','')
        
        # Koordinat (harf ve sayı)
        if len(clean_san) >= 2:
            readable += files.get(clean_san[-2], clean_san[-2]) + " "
            readable += ranks.get(clean_san[-1], clean_san[-1])
            
        return readable.strip()

    def apply_gamma(self, image, gamma=1.4):
        invGamma = 1.0 / gamma
        table = np.array([((i / 255.0) ** invGamma) * 255 for i in np.arange(0, 256)]).astype("uint8")
        return cv2.LUT(image, table)

    def predict_matrix(self, img):
        h, w, _ = img.shape
        sq_h, sq_w = h//8, w//8
        batch = []
        for r in range(8):
            for c in range(8):
                roi = img[r*sq_h:(r+1)*sq_h, c*sq_w:(c+1)*sq_w]
                roi = cv2.resize(roi, (64,64)) / 255.0
                batch.append(roi)
        preds = self.model.predict(np.array(batch), verbose=0)
        classes = np.argmax(preds, axis=1)
        return classes.reshape(8, 8)

    def board_to_matrix(self, board):
        m = np.zeros((8,8), dtype=int)
        for i in range(64):
            p = board.piece_at(i)
            r, c = divmod(i, 8)
            gr, gc = 7-r, c
            if p is None: m[gr][gc] = 0
            elif p.color == chess.WHITE: m[gr][gc] = 1
            else: m[gr][gc] = 2
        return m

    def finalize_game(self, result_code, msg):
        self.game_result = result_code
        self.speak(msg)
        
        # Skor Güncelleme
        ai_pt = 0
        human_pt = 0
        
        if result_code == '1/2-1/2':
            ai_pt = 0.5
            human_pt = 0.5
        elif result_code == '1-0':
            if self.player_side == 'white': human_pt = 1
            else: ai_pt = 1
        elif result_code == '0-1':
            if self.player_side == 'black': human_pt = 1
            else: ai_pt = 1
            
        self.session_score['ai_total'] += ai_pt
        self.session_score['human_total'] += human_pt
        self.session_score['history'].append({'ai': ai_pt, 'human': human_pt})

    def process_frame(self, frame):
        self.mismatch_squares = []
        self.overlay_message = ""
        
        self.update_timer()

        if not self.calibration_done:
            for i, p in enumerate(self.points):
                color = (0, 255, 0) if i < 4 else (0, 0, 255)
                cv2.circle(frame, tuple(p), 8, color, -1)
            
            if len(self.points) < 4:
                return frame
            
            pts1 = np.float32(self.points[:4])
            pts2 = np.float32([[0,0],[640,0],[0,640],[640,640]])
            self.matrix_perspective = cv2.getPerspectiveTransform(pts1, pts2)
            
            self.calibration_done = True
            self.last_time_check = time.time()
            self.speak("Kalibrasyon tamam. İyi oyunlar.")

        if self.calibration_done and self.game_started and \
           self.player_side == 'black' and self.board.turn == chess.WHITE and \
           not self.stockfish_thinking and not self.waiting_for_human_execution and not self.game_result:
             threading.Thread(target=self.run_stockfish).start()

        warped = cv2.warpPerspective(frame, self.matrix_perspective, (640, 640))
        warped_gamma = self.apply_gamma(warped, gamma=1.4)

        if not self.game_started: return frame
        if self.game_result:
            self.overlay_message = f"OYUN BITTI: {self.game_result}"
            self.overlay_color = "red"
            return warped

        is_ai_turn = (self.board.turn == chess.WHITE and self.player_side == 'black') or \
                     (self.board.turn == chess.BLACK and self.player_side == 'white')

        if self.waiting_for_human_execution:
            # DÜZELTME: Artık Türkçe okunuşu ekranda göstermek yerine 
            # speak fonksiyonunda kullanıyoruz, ekranda SAN kalabilir veya 
            # istersen burayı da self.sanitize_tts(self.last_ai_move_san) yapabilirsin.
            self.overlay_message = f"OYNA: {self.last_ai_move_san}" 
            self.overlay_color = "yellow"
            
            try:
                current_matrix = self.predict_matrix(warped)
                expected_matrix = self.board_to_matrix(self.board) 
                
                mismatch = np.where(current_matrix != expected_matrix)
                if len(mismatch[0]) > 0:
                    for r, c in zip(mismatch[0], mismatch[1]):
                        self.mismatch_squares.append([int(r), int(c)])
                        if self.last_move_made:
                            to_sq = self.last_move_made.to_square
                            r_t, c_t = divmod(to_sq, 8)
                            gr, gc = 7-r_t, c_t 
                            if r == gr and c == gc and current_matrix[gr][gc] == 0 and expected_matrix[gr][gc] != 0:
                                sq_h, sq_w = 640 // 8, 640 // 8
                                y1, y2 = gr*sq_h, (gr+1)*sq_h
                                x1, x2 = gc*sq_w, (gc+1)*sq_w
                                roi_gamma = warped_gamma[y1:y2, x1:x2]
                                if np.mean(cv2.cvtColor(roi_gamma, cv2.COLOR_BGR2GRAY)) < 100:
                                    current_matrix[gr][gc] = expected_matrix[gr][gc]

                if np.array_equal(current_matrix, expected_matrix):
                    self.stable_frames += 1
                    if self.stable_frames > 4: 
                        self.speak("Teşekkürler.")
                        self.waiting_for_human_execution = False
                        self.stable_frames = 0
                        if self.time_control_active:
                            if self.board.turn == chess.WHITE: self.black_time += self.time_increment
                            else: self.white_time += self.time_increment
                else:
                    self.stable_frames = 0
            except: pass
            return warped

        if self.stockfish_thinking:
             self.overlay_message = "Stockfish Düşünüyor..."
             self.overlay_color = "cyan"
             return warped

        if not is_ai_turn:
            self.overlay_message = f"SIRA SIZDE"
            self.overlay_color = "#00ff00"
            try:
                current_matrix = self.predict_matrix(warped)
                expected_matrix = self.board_to_matrix(self.board)
                
                detected_move = None
                if not np.array_equal(current_matrix, expected_matrix):
                    for move in self.board.legal_moves:
                        self.board.push(move)
                        if np.array_equal(current_matrix, self.board_to_matrix(self.board)):
                            detected_move = move
                        self.board.pop()
                        if detected_move: break
                
                if detected_move:
                    if detected_move == self.potential_move:
                        self.stable_frames += 1
                    else:
                        self.potential_move = detected_move
                        self.stable_frames = 0
                    
                    self.overlay_message = f"Algilanan: {self.board.san(detected_move)}"
                    self.overlay_color = "orange"
                    
                    if self.stable_frames > self.REQUIRED_STABLE:
                        san = self.board.san(detected_move)
                        
                        # --- SES DÜZELTMESİ BURADA DA YAPILDI ---
                        readable = self.sanitize_tts(san)
                        
                        self.board.push(detected_move)
                        self.last_move_made = detected_move
                        self.history_fens.append(self.board.fen())
                        
                        if self.time_control_active:
                            if self.board.turn == chess.BLACK: self.white_time += self.time_increment
                            else: self.black_time += self.time_increment

                        self.speak(f"{readable} oynadınız.")
                        self.stable_frames = 0
                        self.potential_move = None
                        
                        self.check_game_over()
                        if not self.game_result:
                            threading.Thread(target=self.run_stockfish).start()
                else:
                    self.stable_frames = 0
            except Exception as e:
                pass 

        return warped

    def run_stockfish(self):
        self.stockfish_thinking = True
        time.sleep(1.5) 
        try:
            if not self.engine: return
            result = self.engine.play(self.board, chess.engine.Limit(time=1.0))
            best_move = result.move
            san = self.board.san(best_move)
            
            # --- SES DÜZELTMESİ YAPILDI ---
            readable_move = self.sanitize_tts(san)
            
            info = self.engine.analyse(self.board, chess.engine.Limit(time=0.1))
            score = info["score"].relative.score(mate_score=10000)
            self.eval_bar = 1 / (1 + 10 ** (-score / 400))
            
            self.board.push(best_move)
            self.last_move_made = best_move
            self.last_ai_move_san = san
            self.history_fens.append(self.board.fen())
            
            self.speak(f"Benim hamlem {readable_move}. Lütfen taşımı oynatın.")
            self.waiting_for_human_execution = True
            
            self.check_game_over()
        except Exception as e:
            pass 
        self.stockfish_thinking = False

    def check_game_over(self):
        if self.board.is_checkmate():
            winner = "Siyah" if self.board.turn == chess.WHITE else "Beyaz"
            self.finalize_game("0-1" if winner == "Siyah" else "1-0", f"Şah mat! {winner} kazandı.")
        elif self.board.is_stalemate() or self.board.is_insufficient_material():
            self.finalize_game("1/2-1/2", "Oyun berabere bitti.")

system = ChessSystem()

@app.route('/')
def index(): return render_template('index.html')

def gen_frames():
    cap = cv2.VideoCapture(CAMERA_ID)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FIXED_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FIXED_HEIGHT)
    while True:
        success, frame = cap.read()
        if not success: break
        if frame.shape[1] != FIXED_WIDTH or frame.shape[0] != FIXED_HEIGHT:
            frame = cv2.resize(frame, (FIXED_WIDTH, FIXED_HEIGHT))
        processed_frame = system.process_frame(frame)
        ret, buffer = cv2.imencode('.jpg', processed_frame)
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

@app.route('/video_feed')
def video_feed(): return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/new_game', methods=['POST'])
def new_game_setup():
    data = request.json
    level = int(data.get('level', 1))
    side = data.get('side', 'white')
    time_active = data.get('time_active', False)
    time_min = int(data.get('time_min', 10))
    time_inc = int(data.get('time_inc', 0))
    
    system.reset_system(full_reset=True)
    success = system.start_game_settings(level, side, time_min, time_inc, time_active)
    return jsonify({'status': 'ok' if success else 'error'})

@app.route('/get_state')
def get_state():
    history = []
    temp_board = chess.Board()
    for i, move in enumerate(system.board.move_stack):
        history.append({'san': temp_board.san(move), 'fen': system.history_fens[i+1]})
        temp_board.push(move)
    
    return jsonify({
        'fen': system.board.fen(),
        'turn': 'white' if system.board.turn == chess.WHITE else 'black',
        'is_thinking': system.stockfish_thinking,
        'calibration_done': system.calibration_done,
        'game_result': system.game_result,
        'history': history,
        'waiting_execution': system.waiting_for_human_execution,
        'overlay_message': system.overlay_message,
        'overlay_color': system.overlay_color,
        'mismatch_squares': system.mismatch_squares,
        'eval_bar': system.eval_bar,
        'timers': {'white': int(system.white_time), 'black': int(system.black_time), 'active': system.time_control_active},
        'player_side': system.player_side,
        'session_score': system.session_score
    })

@app.route('/analyze_position', methods=['POST'])
def analyze_position():
    data = request.json
    fen = data.get('fen')
    if not system.engine or not fen: return jsonify({})
    try:
        board = chess.Board(fen)
        info = system.engine.analyse(board, chess.engine.Limit(time=0.1))
        best_move_uci = info["pv"][0].uci() if "pv" in info else None
        score_val = info["score"].relative.score(mate_score=10000)
        eval_norm = 1 / (1 + 10 ** (-score_val / 400))
        return jsonify({'best_move': best_move_uci, 'eval': eval_norm})
    except:
        return jsonify({'best_move': None, 'eval': 0.5})

@app.route('/click_coordinates', methods=['POST'])
def click_coordinates():
    data = request.json
    real_x = int(data['x'] * FIXED_WIDTH)
    real_y = int(data['y'] * FIXED_HEIGHT)
    if len(system.points) < 4: system.points.append((real_x, real_y))
    return jsonify({'status': 'ok'})

@app.route('/reset_calibration')
def reset_calibration():
    system.reset_system(full_reset=False)
    return jsonify({'status': 'reset'})

@app.route('/action/undo')
def undo():
    if system.game_result: return jsonify({'status': 'ok'})
    stack_len = len(system.board.move_stack)
    if stack_len >= 2:
        system.board.pop(); system.history_fens.pop()
        system.board.pop(); system.history_fens.pop()
        system.waiting_for_human_execution = False 
        system.speak("Geri aldım.")
    elif stack_len == 1:
        system.board.pop(); system.history_fens.pop()
        system.waiting_for_human_execution = False
        system.speak("İlk hamle geri alındı.")
    return jsonify({'status': 'ok'})

@app.route('/action/resign')
def resign():
    system.finalize_game("0-1" if system.player_side == 'white' else "1-0", "Terk ettiniz.")
    return jsonify({'status': 'ok'})

@app.route('/action/draw')
def draw():
    system.finalize_game("1/2-1/2", "Beraberlik.")
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(debug=True, threaded=True)