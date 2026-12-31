import threading
import time
from PIL import ImageGrab
import requests
import tkinter as tk
from tkinter import scrolledtext
import json
import base64
import hashlib
from io import BytesIO

class ScreenReaderLLM:
    def __init__(self, root):
        self.root = root
        self.root.title("Screen Reader + LLM Explainer")
        self.root.geometry("1200x700")
        
        self.LM_STUDIO_URL = "http://10.0.0.61:1234/v1/chat/completions"
        self.MODEL = "qwen3 vl 8b gguf"
        self.INTERVAL = 10
        self.running = False
        
        self.status_label = tk.Label(root, text="Ready", fg="white", bg="green", pady=10, font=("Arial", 12, "bold"))
        self.status_label.pack(fill=tk.X)
        
        button_frame = tk.Frame(root, bg="lightgray")
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        self.start_btn = tk.Button(button_frame, text="Start Monitoring", command=self.start, bg="green", fg="white", padx=10, pady=5, font=("Arial", 10))
        self.start_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn = tk.Button(button_frame, text="Stop", command=self.stop, bg="red", fg="white", padx=10, pady=5, font=("Arial", 10))
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        self.text_display = scrolledtext.ScrolledText(root, wrap=tk.WORD, height=25, bg="black", fg="lime", font=("Courier", 9))
        self.text_display.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.monitor_thread = None
        self.last_image_hash = None
        self.last_response = None
        self.update_count = 0
        self.error_count = 0
    
    def capture_screen(self):
        screenshot = ImageGrab.grab()
        if screenshot.width > 1920:
            screenshot = screenshot.resize((1920, int(screenshot.height * 1920 / screenshot.width)))
        return screenshot
    
    def get_image_hash(self, image):
        return hashlib.md5(image.tobytes()).hexdigest()
    
    def image_to_base64(self, image):
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()
    
    def filter_response(self, response):
        lines = response.split('\n')
        filtered = []
        
        for line in lines:
            line = line.strip()
            
            if not line:
                continue
            if 'nothing' in line.lower():
                continue
            
            filtered.append(line)
        
        result = '\n'.join(filtered).strip()
        
        if not result:
            return None
        
        return result
    
    def query_llm_with_vision(self, image):
        try:
            image_base64 = self.image_to_base64(image)
            
            prompt = """FOCUS ON ONLY THE FIRST MAIN QUESTION VISIBLE ON SCREEN.
Ignore any other questions below it.

For the primary question:
- State the question
- Give the correct answer(s)

Be concise. Do NOT include multiple questions."""
            
            response = requests.post(
                self.LM_STUDIO_URL,
                headers={"Content-Type": "application/json"},
                json={
                    "model": self.MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/png;base64,{image_base64}"
                                    }
                                },
                                {
                                    "type": "text",
                                    "text": prompt
                                }
                            ]
                        }
                    ],
                    "max_tokens": 200,
                    "temperature": 0.5
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if 'choices' in data and len(data['choices']) > 0:
                    raw_answer = data['choices'][0]['message']['content'].strip()
                    filtered = self.filter_response(raw_answer)
                    self.error_count = 0
                    return filtered
            return None
                
        except requests.exceptions.Timeout:
            self.error_count += 1
            if self.error_count > 3:
                return "ERROR: LM Studio timeout"
            return None
        except requests.exceptions.ConnectionError:
            self.error_count += 1
            if self.error_count > 3:
                return "ERROR: Lost connection to LM Studio"
            return None
        except Exception as e:
            self.error_count += 1
            if self.error_count > 3:
                return f"ERROR: {str(e)}"
            return None
    
    def monitor_loop(self):
        while self.running:
            try:
                image = self.capture_screen()
                current_hash = self.get_image_hash(image)
                
                if current_hash != self.last_image_hash:
                    self.update_count += 1
                    
                    response = self.query_llm_with_vision(image)
                    
                    if response and response != self.last_response:
                        self.text_display.config(state=tk.NORMAL)
                        self.text_display.insert(tk.END, f"\n[{time.strftime('%H:%M:%S')}]\n{response}\n")
                        self.text_display.see(tk.END)
                        
                        if int(self.text_display.index('end-1c').split('.')[0]) > 3000:
                            self.text_display.delete('1.0', '100.0')
                        
                        self.last_response = response
                    
                    self.last_image_hash = current_hash
                    self.status_label.config(text=f"Monitoring... (Updates: {self.update_count})", fg="white", bg="green")
                
            except Exception as e:
                print(f"Error: {e}")
                self.status_label.config(text="Error", fg="white", bg="red")
            
            time.sleep(self.INTERVAL)
    
    def start(self):
        if not self.running:
            self.running = True
            self.last_image_hash = None
            self.last_response = None
            self.update_count = 0
            self.error_count = 0
            self.text_display.delete('1.0', tk.END)
            self.text_display.insert(tk.END, "[Monitoring started with Qwen3 VL 8B...]\n")
            self.status_label.config(text="Starting...", fg="white", bg="blue")
            self.monitor_thread = threading.Thread(target=self.monitor_loop, daemon=True)
            self.monitor_thread.start()
    
    def stop(self):
        self.running = False
        self.text_display.insert(tk.END, "\n[Stopped]\n")
        self.status_label.config(text="Stopped", fg="white", bg="red")


if __name__ == "__main__":
    root = tk.Tk()
    app = ScreenReaderLLM(root)
    root.after(500, app.start)
    root.mainloop()
