♞ ChessVizor
================

**ChessVizor** is an AI-powered chess assistant with a modern interface that monitors your physical chess board via a camera, detects moves in real-time, and plays against you using the Stockfish engine.

<img src="preview.png" width="450">

🚀 Features
-----------

*   **👁️ Computer Vision:** Detects physical chess pieces and board state in real-time using OpenCV and a custom-trained CNN (Convolutional Neural Network) model.
    
*   **🤖 AI Opponent:** Fully integrated with **Stockfish**, one of the world's strongest chess engines.
    
*   **🎙️ Voice Assistant (TTS):** Announces moves audibly (e.g., _"Queen to g5"_).
    
*   **🎨 Modern Web Interface:**
    
    *   Dark and Light theme support.
        
    *   Responsive and stylish design.
        
*   **📊 Analysis Mode:** Rewind moves after the game and visualize Stockfish's best move suggestions with dynamic arrows on the board.
    
*   **⏱️ Game Control:**
    
    *   Time controls (Bullet, Blitz, Rapid, Classical, and Custom).
        
    *   Undo moves.
        
    *   Resign and Offer Draw options.
        
    *   Real-time advantage bar (Eval Bar).
        
    *   Live session scoreboard.
        

🛠️ Installation
----------------

Follow these steps to run the project on your local machine.

### Requirements

*   Python 3.8 or higher
    
*   Webcam (USB or Laptop camera)
    
*   [Stockfish Chess Engine](https://stockfishchess.org/download/)
    

### 1\. Clone the Repository

Bash

`   git clone https://github.com/efeedemirci/ChessVizor.git  cd ChessVizor   `

### 2\. Create a Virtual Environment (Recommended)

Bash

`   python -m venv venv  # For Windows:  venv\Scripts\activate  # For Mac/Linux:  source venv/bin/activate   `

### 3\. Install Dependencies

Bash

`   pip install -r requirements.txt   `

### 4\. Stockfish Setup

1.  Download the version appropriate for your operating system from the [official Stockfish website](https://stockfishchess.org/download/).
    
2.  Rename the downloaded .exe file to stockfish.exe.
    
3.  Move this file to the **main directory** of the project (the same location as gui\_main.py).
    

🎮 Usage
--------

1.  Bash ` python gui_main.py `
    
2.  Open your browser and navigate to: http://127.0.0.1:5000

3.  **Settings:** Select your playing color, difficulty level, and time control.
    
4.  **Calibration:** Position your camera to have a full view of the chess board. Follow the on-screen instructions to select the 4 corners of the board (a8, h8, a1, h1).
    
5.  **Play:** Make your move on the physical board; the system will automatically detect it and announce the opponent's move both visually and audibly.
    

📂 Project Structure
--------------------

*   **ChessVizor/**
    
    *   **static/** (CSS, JS, and Images)
        
        *   style.css (Interface styles)
            
        *   script.js (Frontend logic)
            
        *   logo\_dark.png (Dark theme logo)
            
        *   logo\_white.png (Light theme logo)
            
    *   **templates/**
        
        *   index.html (Main HTML file)
            
    *   gui\_main.py (Flask server and Game loop)
        
    *   chess\_modeli.h5 (Trained CNN Model)
        
    *   stockfish.exe (Chess Engine)
        
    *   requirements.txt (Dependencies)
        
    *   README.md (Documentation)
        

🤝 Contributing
---------------

Contributions are welcome! Please open an issue first to discuss what you would like to change.

1.  Fork this repository.
    
2.  Create a new Branch (git checkout -b feature/NewFeature).
    
3.  Commit your changes (git commit -m 'Added new feature').
    
4.  Push to the Branch (git push origin feature/NewFeature).
    
5.  Open a Pull Request.
    

📄 License
----------

This project is licensed under the MIT License. See the LICENSE file for details.

**Developer:** İzzet Efe Demirci - efeedemirci