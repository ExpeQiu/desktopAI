import tkinter as tk
import tkinter.font as tkfont
import csv
import random
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
import requests
import json
import threading
import time
import calendar
from datetime import datetime

# Configuration
# You can set this environment variable or hardcode your key here for the AI features
API_KEY = os.environ.get("OPENAI_API_KEY", "")
API_URL = "https://api.openai-proxy.org/v1/chat/completions"
AI_MODEL = "gpt-4o"

# Timers
QUOTE_INTERVAL_MS = 900000     # 15 minutes
QUESTION_INTERVAL_MS = 1200000 # 20 minutes (How often AI asks a question)

class AIService:
    @staticmethod
    def get_profound_question():
        """Fetches a profound question from AI or returns a mock one."""
        if not API_KEY:
            return AIService.get_mock_question()
        
        try:
            headers = {
                "Authorization": f"Bearer {API_KEY}", 
                "Content-Type": "application/json"
            }
            data = {
                "model": AI_MODEL,
                "messages": [
                    {"role": "system", "content": "You are a philosopher. Ask a profound, thought-provoking question about life, existence, or ethics. Keep it under 30 words."},
                    {"role": "user", "content": "Ask me a question."}
                ],
                "temperature": 0.9
            }
            response = requests.post(API_URL, headers=headers, json=data, timeout=10)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"API Error (Question): {e}")
            return AIService.get_mock_question()

    @staticmethod
    def get_ai_answer(question):
        """Fetches an answer from AI for the given question."""
        if not API_KEY:
            return AIService.get_mock_answer(question)
            
        try:
            headers = {
                "Authorization": f"Bearer {API_KEY}", 
                "Content-Type": "application/json"
            }
            data = {
                "model": AI_MODEL,
                "messages": [
                    {"role": "system", "content": "You are a wise philosopher. Provide a profound and insightful answer to the user's question. Keep it concise (under 50 words)."},
                    {"role": "user", "content": question}
                ],
                "temperature": 0.7
            }
            response = requests.post(API_URL, headers=headers, json=data, timeout=10)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"API Error (Answer): {e}")
            return "当前无法生成回答，请检查 API Key 或网络连接。"

    @staticmethod
    def analyze_diary(content):
        """Analyzes the diary content, provides a summary and inspiration."""
        if not API_KEY:
            return AIService.get_mock_analysis(content)
            
        try:
            headers = {
                "Authorization": f"Bearer {API_KEY}", 
                "Content-Type": "application/json"
            }
            prompt = f"Analyze the following diary entry. Summarize it into a paragraph of about 300 words (in Chinese), and provide some inspiring thoughts or advice based on the content.\n\nDiary Content:\n{content}"
            
            data = {
                "model": AI_MODEL,
                "messages": [
                    {"role": "system", "content": "You are a helpful and wise AI assistant. You help the user reflect on their day."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7
            }
            response = requests.post(API_URL, headers=headers, json=data, timeout=20)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"API Error (Analysis): {e}")
            return f"Error analyzing diary: {e}"

    @staticmethod
    def get_mock_question():
        questions = [
            "今天你学到的最重要的一件事是什么？",
            "如果你能改变世界的一件事，那会是什么？",
            "成功对你来说真正意味着什么？",
            "当没有人注视你时，你是谁？",
            "痛苦存在的意义是什么？",
            "你是在认真生活，还是只是在维持存在？",
            "你还抓着什么不肯放下？"
        ]
        return random.choice(questions)

    @staticmethod
    def get_mock_answer(question):
        return f"这是一个很值得思考的问题。若想获得真实 AI 回应，请配置 OPENAI_API_KEY。（当前为模拟回答，对应问题：{question}）"

    @staticmethod
    def get_mock_analysis(content):
        return f"**总结：**\n根据你的笔记，今天似乎是充满反思的一天。（这是模拟总结，请配置 API Key 以获取真实分析）\n\n**启发：**\n继续前行！生活是一场旅程。"

class DiaryWindow:
    def shift_color(self, color, factor):
        color = color.lstrip("#")
        r = int(color[0:2], 16)
        g = int(color[2:4], 16)
        b = int(color[4:6], 16)
        r = min(255, int(r + (255 - r) * factor))
        g = min(255, int(g + (255 - g) * factor))
        b = min(255, int(b + (255 - b) * factor))
        return f"#{r:02x}{g:02x}{b:02x}"

    def create_clickable_label(self, parent, text, command, bg, fg="white", font=("Helvetica", 10, "bold"), padx=12, pady=6):
        label = tk.Label(parent, text=text, bg=bg, fg=fg, font=font, cursor="hand2", padx=padx, pady=pady)
        label.base_bg = bg
        label.base_fg = fg
        label.hover_bg = self.shift_color(bg, 0.12)
        label.bind("<Button-1>", lambda _event: command())
        label.bind("<Enter>", lambda _event: label.config(bg=label.hover_bg))
        label.bind("<Leave>", lambda _event: label.config(bg=label.base_bg, fg=label.base_fg))
        return label

    def get_theme_palette(self):
        if self.theme_mode == "light":
            return {
                "bg": "#f3f6fb",
                "text": "#1f2937",
                "muted": "#5b6472",
                "hint": "#4b5563",
                "input_bg": "#ffffff",
                "input_border": "#d8e1ec",
                "path": "#2563eb",
                "selection": "#bfdbfe",
                "selection_text": "#0f172a",
                "todo_pending_bg": "#dbeafe",
                "todo_pending_fg": "#1d4ed8",
                "todo_done_bg": "#dcfce7",
                "todo_done_fg": "#166534",
                "heading_fg": "#111827",
                "theme_btn": "#e2e8f0",
                "theme_btn_fg": "#0f172a",
            }

        return {
            "bg": self.bg_color,
            "text": self.text_color,
            "muted": "#95a5a6",
            "hint": "#b8c4d2",
            "input_bg": self.input_bg,
            "input_border": "#48627b",
            "path": "#60a5fa",
            "selection": "#1d4ed8",
            "selection_text": "#eff6ff",
            "todo_pending_bg": "#1e3a5f",
            "todo_pending_fg": "#bfdbfe",
            "todo_done_bg": "#1c4532",
            "todo_done_fg": "#bbf7d0",
            "heading_fg": "#f8fafc",
            "theme_btn": "#475569",
            "theme_btn_fg": "#f8fafc",
        }

    def set_window_size(self, width, height):
        x = self.top.winfo_x()
        y = self.top.winfo_y()

        if x <= 0 and y <= 0 and hasattr(self, "parent"):
            x = self.parent.winfo_x()
            y = self.parent.winfo_y() + self.parent.winfo_height() + 10

        self.top.geometry(f"{width}x{height}+{x}+{y}")

    def configure_text_tags(self):
        base_font = tkfont.Font(font=self.thoughts_text.cget("font"))
        heading_font = base_font.copy()
        heading_font.configure(weight="bold")
        done_font = base_font.copy()
        done_font.configure(overstrike=1)

        palette = self.get_theme_palette()
        self.thoughts_text.tag_configure("markdown_heading", font=heading_font, foreground=palette["heading_fg"], spacing1=6, spacing3=4)
        self.thoughts_text.tag_configure("todo_pending", background=palette["todo_pending_bg"], foreground=palette["todo_pending_fg"], lmargin1=12, lmargin2=28, spacing1=2, spacing3=2)
        self.thoughts_text.tag_configure("todo_done", background=palette["todo_done_bg"], foreground=palette["todo_done_fg"], font=done_font, lmargin1=12, lmargin2=28, spacing1=2, spacing3=2)
        self.thoughts_text.tag_bind("todo_pending", "<Button-1>", self.on_todo_click)
        self.thoughts_text.tag_bind("todo_done", "<Button-1>", self.on_todo_click)

    def refresh_text_highlights(self):
        for tag_name in ("markdown_heading", "todo_pending", "todo_done"):
            self.thoughts_text.tag_remove(tag_name, "1.0", tk.END)

        last_line = int(self.thoughts_text.index("end-1c").split(".")[0])
        for line_number in range(1, last_line + 1):
            line_start = f"{line_number}.0"
            line_end = f"{line_number}.end"
            line_text = self.thoughts_text.get(line_start, line_end).strip()

            if not line_text:
                continue

            if line_text.startswith("#"):
                self.thoughts_text.tag_add("markdown_heading", line_start, line_end)

            if line_text.startswith(("- [x]", "* [x]")):
                self.thoughts_text.tag_add("todo_done", line_start, line_end)
            elif line_text.startswith(("- [ ]", "* [ ]")):
                self.thoughts_text.tag_add("todo_pending", line_start, line_end)

    def toggle_todo_line(self, index):
        line_number = index.split(".")[0]
        line_start = f"{line_number}.0"
        line_end = f"{line_number}.end"
        line_text = self.thoughts_text.get(line_start, line_end)

        updated_line = None
        if line_text.startswith("- [ ]"):
            updated_line = line_text.replace("- [ ]", "- [x]", 1)
        elif line_text.startswith("* [ ]"):
            updated_line = line_text.replace("* [ ]", "* [x]", 1)
        elif line_text.startswith("- [x]"):
            updated_line = line_text.replace("- [x]", "- [ ]", 1)
        elif line_text.startswith("* [x]"):
            updated_line = line_text.replace("* [x]", "* [ ]", 1)

        if updated_line is None:
            return False

        self.thoughts_text.delete(line_start, line_end)
        self.thoughts_text.insert(line_start, updated_line)
        self.thoughts_text.mark_set("insert", line_end)
        self.on_text_change()
        return True

    def on_todo_click(self, event):
        index = self.thoughts_text.index(f"@{event.x},{event.y}")
        if self.toggle_todo_line(index):
            return "break"

    def toggle_theme(self):
        self.theme_mode = "light" if self.theme_mode == "dark" else "dark"
        self.apply_theme()

    def change_font_size(self, delta):
        self.base_font_size = max(13, min(22, self.base_font_size + delta))
        self.update_editor_mode()
        self.configure_text_tags()
        self.refresh_text_highlights()

    def apply_theme(self):
        palette = self.get_theme_palette()
        self.top.configure(bg=palette["bg"])
        self.header_frame.config(bg=palette["bg"])
        self.header_actions.config(bg=palette["bg"])
        self.mood_section.config(bg=palette["bg"])
        self.mood_frame.config(bg=palette["bg"])
        self.toolbar_frame.config(bg=palette["bg"])
        self.template_frame.config(bg=palette["bg"])
        self.btn_frame.config(bg=palette["bg"])
        self.title_label.config(bg=palette["bg"], fg=palette["text"])
        self.status_label.config(bg=palette["bg"])
        self.path_label.config(bg=palette["bg"], fg=palette["path"])
        self.mood_title_label.config(bg=palette["bg"], fg=palette["text"])
        self.mood_display.config(bg=palette["bg"], fg=palette["text"])
        self.editor_label.config(bg=palette["bg"], fg=palette["text"])
        self.editor_hint.config(bg=palette["bg"], fg=palette["hint"])
        for widget in (self.theme_btn, self.font_down_btn, self.font_up_btn):
            widget.base_bg = palette["theme_btn"]
            widget.base_fg = palette["theme_btn_fg"]
            widget.hover_bg = self.shift_color(palette["theme_btn"], 0.12)
            widget.config(bg=widget.base_bg, fg=widget.base_fg)
        self.theme_btn.config(text="浅色" if self.theme_mode == "dark" else "深色")
        self.thoughts_text.config(
            bg=palette["input_bg"],
            fg=palette["text"],
            insertbackground=palette["text"],
            selectbackground=palette["selection"],
            selectforeground=palette["selection_text"],
            highlightthickness=1,
            highlightbackground=palette["input_border"],
            highlightcolor=palette["input_border"],
        )

        for emo, btn in self.emoji_buttons.items():
            if emo == self.mood_var.get():
                btn.config(bg="#ecf0f1" if self.theme_mode == "dark" else "#dbeafe", fg="#2c3e50" if self.theme_mode == "dark" else "#1e3a8a")
            else:
                btn.config(bg=palette["input_bg"], fg=palette["text"])

        self.configure_text_tags()
        self.refresh_text_highlights()

    def __init__(self, parent, date_str, bg_color, text_color, input_bg):
        self.parent = parent
        self.top = tk.Toplevel(parent)
        self.top.title(f"今日事项 - {date_str}")
        self.date_str = date_str
        self.input_bg = input_bg
        self.text_color = text_color
        self.bg_color = bg_color
        self.theme_mode = "dark"
        self.base_font_size = 15
        
        # Auto-save state
        self.auto_save_timer = None
        self.auto_save_interval = 30000  # 30 seconds
        self.last_saved_content = ""
        self.is_saving = False
        
        # Style
        self.top.configure(bg=bg_color)
        
        # Position
        x = parent.winfo_x()
        y = parent.winfo_y() + parent.winfo_height() + 10
        self.top.geometry(f"720x760+{x}+{y}")
        self.top.minsize(620, 640)
        
        # Header frame with status
        self.header_frame = tk.Frame(self.top, bg=bg_color)
        self.header_frame.pack(fill=tk.X, padx=12, pady=12)
        
        self.title_label = tk.Label(self.header_frame, text=f"今日事项 · {date_str}", bg=bg_color, fg=text_color, font=("Helvetica", 16, "bold"))
        self.title_label.pack(side=tk.LEFT)
        
        # Status label for auto-save
        self.status_label = tk.Label(self.header_frame, text="", bg=bg_color, fg="#95a5a6", font=("Helvetica", 10))
        self.status_label.pack(side=tk.RIGHT)

        self.header_actions = tk.Frame(self.header_frame, bg=bg_color)
        self.header_actions.pack(side=tk.RIGHT, padx=(0, 8))

        self.theme_btn = self.create_clickable_label(self.header_actions, "浅色", self.toggle_theme, "#475569", font=("Helvetica", 9, "bold"), padx=10, pady=4)
        self.theme_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.font_down_btn = self.create_clickable_label(self.header_actions, "A-", lambda: self.change_font_size(-1), "#475569", font=("Helvetica", 9, "bold"), padx=8, pady=4)
        self.font_down_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.font_up_btn = self.create_clickable_label(self.header_actions, "A+", lambda: self.change_font_size(1), "#475569", font=("Helvetica", 9, "bold"), padx=8, pady=4)
        self.font_up_btn.pack(side=tk.LEFT)
        
        # Path indicator (shows where file will be saved)
        self.path_label = tk.Label(self.top, text="", bg=bg_color, fg="#9fb3c8", font=("Helvetica", 9), anchor="w")
        self.path_label.pack(fill=tk.X, padx=10, pady=(0, 5))
        self.current_target_folder = None
        self.current_file_path = None
        self.file_format = "raw"
        
        self.mood_section = tk.Frame(self.top, bg=bg_color)
        self.mood_section.pack(fill=tk.X)
        self.mood_title_label = tk.Label(self.mood_section, text="今日状态", bg=bg_color, fg=text_color, font=("Helvetica", 11, "bold"))
        self.mood_title_label.pack(anchor="w", padx=10)
        
        # Mood Selection
        self.mood_var = tk.StringVar(value="")
        self.mood_frame = tk.Frame(self.mood_section, bg=bg_color)
        self.mood_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        self.emoji_buttons = {}
        emojis = ["😀", "😐", "😢", "😠", "😴", "🤩"]
        for emo in emojis:
            btn = tk.Button(self.mood_frame, text=emo, command=lambda e=emo: self.select_mood(e),
                            bg=input_bg, fg=text_color, font=("Segoe UI Emoji", 14), 
                            width=3, relief="flat", borderwidth=0, highlightthickness=1)
            btn.pack(side=tk.LEFT, padx=2)
            self.emoji_buttons[emo] = btn
            
        self.mood_display = tk.Label(self.mood_frame, text="", bg=bg_color, fg=text_color, font=("Segoe UI Emoji", 14))
        self.mood_display.pack(side=tk.LEFT, padx=10)
        
        self.editor_label = tk.Label(self.top, text="今日事项", bg=bg_color, fg=text_color, font=("Helvetica", 10, "bold"))
        self.editor_label.pack(anchor="w", padx=10)

        self.editor_hint = tk.Label(self.top, text="可直接编辑 Markdown，适合 Obsidian 日记与待办清单。", bg=bg_color, fg="#b8c4d2", font=("Helvetica", 10), anchor="w")
        self.editor_hint.pack(fill=tk.X, padx=10, pady=(0, 6))

        self.toolbar_frame = tk.Frame(self.top, bg=bg_color)
        self.toolbar_frame.pack(fill=tk.X, padx=10, pady=(0, 8))

        self.todo_btn = self.create_clickable_label(self.toolbar_frame, "待办", lambda: self.insert_markdown_line("- [ ] "), "#3b82f6")
        self.todo_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.done_btn = self.create_clickable_label(self.toolbar_frame, "已完成", lambda: self.insert_markdown_line("- [x] "), "#10b981")
        self.done_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.divider_btn = self.create_clickable_label(self.toolbar_frame, "分隔线", lambda: self.insert_markdown_line("---"), "#64748b")
        self.divider_btn.pack(side=tk.LEFT)

        self.template_frame = tk.Frame(self.top, bg=bg_color)
        self.template_frame.pack(fill=tk.X, padx=10, pady=(0, 8))

        self.focus_btn = self.create_clickable_label(self.template_frame, "今日重点", lambda: self.insert_markdown_block("## 今日重点\n- [ ] "), "#ef4444")
        self.focus_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.schedule_btn = self.create_clickable_label(self.template_frame, "时间安排", lambda: self.insert_markdown_block("## 时间安排\n- [ ] "), "#f59e0b")
        self.schedule_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.review_btn = self.create_clickable_label(self.template_frame, "复盘", lambda: self.insert_markdown_block("## 复盘\n- 完成了什么\n- 遇到了什么\n- 下一步是什么"), "#8b5cf6")
        self.review_btn.pack(side=tk.LEFT)

        self.thoughts_text = tk.Text(self.top, bg=input_bg, fg=text_color, insertbackground=text_color, 
                                     font=("Helvetica", 15), height=15, width=72, wrap=tk.WORD,
                                     relief="flat", borderwidth=0, highlightthickness=1, padx=18, pady=16, spacing1=3, spacing3=6, undo=True)
        self.thoughts_text.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 12))
        
        # Bind text change events for auto-save
        self.thoughts_text.bind("<KeyRelease>", self.on_text_change)
        self.thoughts_text.bind("<ButtonRelease>", self.on_text_change)
        
        # Button Frame
        self.btn_frame = tk.Frame(self.top, bg=bg_color)
        self.btn_frame.pack(fill=tk.X, padx=12, pady=12)

        # AI Analysis Button
        self.ai_btn = self.create_clickable_label(self.btn_frame, "✨ AI 梳理", self.analyze, "#8e44ad")
        self.ai_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        save_btn = self.create_clickable_label(self.btn_frame, "保存并关闭", self.save, "#27ae60", fg="black")
        save_btn.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0))
        
        # Initialize storage path
        self.storage_path = self.resolve_storage_path()
        
        # Initialize path indicator after UI is ready
        self.top.after(100, self.update_path_indicator)
        
        self.load()
        
        # Initialize auto-save timer
        self.schedule_auto_save()
        self.apply_theme()
        
        # Handle window close
        self.top.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def on_text_change(self, event=None):
        """Triggered when text changes, schedules auto-save"""
        self.schedule_auto_save()
        self.refresh_text_highlights()
    
    def schedule_auto_save(self):
        """Schedule auto-save after delay"""
        if self.auto_save_timer:
            self.top.after_cancel(self.auto_save_timer)
        self.auto_save_timer = self.top.after(self.auto_save_interval, self.auto_save)
    
    def on_close(self):
        """Handle window close - save before closing"""
        if not self.is_saving:
            self.auto_save(silent=True)
        self.top.destroy()
    
    def select_mood(self, mood):
        self.mood_var.set(mood)
        self.mood_display.config(text=f"已选择：{mood}" if mood else "")
        
        # Update button visual state
        for emo, btn in self.emoji_buttons.items():
            if emo == mood:
                # Highlight selected (white bg, dark text) - removed border
                btn.config(bg="#ecf0f1", fg="#2c3e50", relief="flat", borderwidth=0) 
            else:
                # Reset others
                btn.config(bg=self.input_bg, fg=self.text_color, relief="flat", borderwidth=0)
        
    def analyze(self):
        thoughts = self.thoughts_text.get("1.0", tk.END).strip()
        if not thoughts:
            return
            
        # Show loading...
        self.show_analysis_window("AI 正在梳理内容，请稍候。", loading=True)
        
        def run_analysis():
            result = AIService.analyze_diary(thoughts)
            self.top.after(0, lambda: self.show_analysis_window(result, loading=False))
            
        threading.Thread(target=run_analysis, daemon=True).start()
        
    def show_analysis_window(self, content, loading=False):
        if hasattr(self, 'analysis_window') and self.analysis_window.winfo_exists():
            self.analysis_window.destroy()
            
        self.analysis_window = tk.Toplevel(self.top)
        self.analysis_window.title("AI 梳理结果")
        # Position relative to parent
        x = self.top.winfo_x() + 50
        y = self.top.winfo_y() + 50
        self.analysis_window.geometry(f"400x500+{x}+{y}")
        self.analysis_window.configure(bg=self.top.cget('bg'))
        
        bg_color = self.top.cget('bg')
        text_color = self.text_color
        
        tk.Label(self.analysis_window, text="AI 总结与启发", 
                 bg=bg_color, fg=text_color, font=("Helvetica", 14, "bold")).pack(pady=10)
        
        text_area = tk.Text(self.analysis_window, bg=self.input_bg, fg=text_color, 
                            font=("Helvetica", 12), wrap=tk.WORD,
                            relief="flat", borderwidth=0, highlightthickness=0)
        text_area.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text_area.insert("1.0", content)
        text_area.config(state=tk.DISABLED) # Read-only
        
        if not loading:
            close_btn = self.create_clickable_label(self.analysis_window, "关闭", self.analysis_window.destroy, "#95a5a6", fg="black")
            close_btn.pack(pady=10)

    def resolve_storage_path(self):
        """Determine and cache storage path"""
        # Specific iCloud path requested by user (using expanduser for portability)
        # Assuming user structure is ~/Library/...
        icloud_base = os.path.expanduser("~/Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday")
        
        # Ensure local folder is absolute
        local_base = os.path.abspath(os.path.join(os.path.dirname(__file__), "diary"))
        
        target_folder = None
        
        # Check iCloud folder accessibility
        try:
            # Check if iCloud folder exists
            if os.path.exists(icloud_base):
                # Verify write permission by attempting to write a test file
                try:
                    test_file = os.path.join(icloud_base, ".perm_check")
                    with open(test_file, "w") as f:
                        f.write("test")
                    os.remove(test_file)
                    target_folder = icloud_base
                except (OSError, PermissionError, IOError) as e:
                    print(f"Warning: Cannot write to iCloud folder: {e}")
            else:
                # Try to create the folder
                try:
                    os.makedirs(icloud_base, exist_ok=True)
                    # Verify we can write
                    test_file = os.path.join(icloud_base, ".perm_check")
                    with open(test_file, "w") as f:
                        f.write("test")
                    os.remove(test_file)
                    target_folder = icloud_base
                except (OSError, PermissionError, IOError):
                    print(f"Warning: Cannot create/access iCloud folder. Using local fallback.")
        except Exception as e:
            print(f"Error checking iCloud path: {e}. Using local fallback.")

        # Fallback to local folder if iCloud not accessible
        if target_folder is None:
            target_folder = local_base
            # Ensure local folder exists
            try:
                os.makedirs(target_folder, exist_ok=True)
            except OSError as e:
                print(f"Error creating local diary folder: {e}")
        
        return target_folder

    def get_file_path(self):
        """Get the full file path for diary"""
        if not hasattr(self, 'storage_path') or not self.storage_path:
             self.storage_path = self.resolve_storage_path()
             
        return os.path.join(self.storage_path, f"{self.date_str}.md")
    
    def update_path_indicator(self):
        """Update the path indicator to show where file will be saved"""
        try:
            if hasattr(self, 'storage_path') and self.storage_path:
                if "iCloud" in self.storage_path:
                    self.path_label.config(text="📁 iCloud Obsidian", fg="#3498db")
                else:
                    # Show truncated path if too long
                    display_path = self.storage_path
                    if len(display_path) > 40:
                        display_path = "..." + display_path[-37:]
                    self.path_label.config(text=f"📁 {display_path}", fg="#95a5a6")
        except Exception as e:
            print(f"Error updating path indicator: {e}")

    def is_structured_diary_content(self, content):
        return "## Mood" in content and "## Thoughts" in content

    def parse_diary_content(self, content):
        mood = ""
        thoughts = content.strip()

        if self.is_structured_diary_content(content):
            self.file_format = "structured"
            parts = content.split("## Thoughts", 1)
            if len(parts) > 1:
                thoughts = parts[1].strip()
                mood_part = parts[0].split("## Mood", 1)
                if len(mood_part) > 1:
                    mood = mood_part[1].strip()
        else:
            self.file_format = "raw"

        return mood, thoughts

    def build_diary_content(self, mood, thoughts):
        thoughts = thoughts.strip()

        if self.file_format == "raw":
            return f"{thoughts}\n" if thoughts else ""

        return f"# Date: {self.date_str}\n\n## Mood\n{mood}\n\n## Thoughts\n{thoughts}\n"

    def update_editor_mode(self):
        is_raw = self.file_format == "raw"

        self.top.title(("今日事项" if is_raw else "今日日记") + f" - {self.date_str}")
        self.title_label.config(text=("今日事项" if is_raw else "今日日记") + f" · {self.date_str}")
        self.editor_label.config(text="Markdown 内容" if is_raw else "想法记录")
        self.editor_hint.config(
            text="可直接编辑 Markdown，适合 Obsidian 日记与待办清单。" if is_raw else "当前文件使用组件日记格式，可记录心情与想法。"
        )
        self.ai_btn.config(text="✨ AI 梳理" if is_raw else "✨ AI 分析")
        self.set_window_size(720 if is_raw else 560, 760 if is_raw else 680)
        self.thoughts_text.config(font=("Menlo", self.base_font_size) if is_raw else ("Helvetica", max(13, self.base_font_size - 1)))

        if is_raw:
            if self.mood_section.winfo_manager():
                self.mood_section.pack_forget()
            if not self.toolbar_frame.winfo_manager():
                self.toolbar_frame.pack(fill=tk.X, padx=10, pady=(0, 8), before=self.thoughts_text)
            if not self.template_frame.winfo_manager():
                self.template_frame.pack(fill=tk.X, padx=10, pady=(0, 8), before=self.thoughts_text)
        else:
            if not self.mood_section.winfo_manager():
                self.mood_section.pack(fill=tk.X, before=self.editor_label)
            if self.toolbar_frame.winfo_manager():
                self.toolbar_frame.pack_forget()
            if self.template_frame.winfo_manager():
                self.template_frame.pack_forget()

    def insert_markdown_line(self, prefix):
        self.thoughts_text.focus_set()
        line_start = self.thoughts_text.index("insert linestart")
        line_end = self.thoughts_text.index("insert lineend")
        current_line = self.thoughts_text.get(line_start, line_end)

        if current_line.strip():
            insert_text = f"\n{prefix}"
            self.thoughts_text.insert("insert", insert_text)
        else:
            self.thoughts_text.insert(line_start, prefix)

        self.on_text_change()

    def insert_markdown_block(self, block):
        existing = self.thoughts_text.get("1.0", tk.END).strip()
        insert_text = block if not existing else f"\n\n{block}"
        self.thoughts_text.focus_set()
        self.thoughts_text.insert("insert", insert_text)
        self.on_text_change()
        
    def auto_save(self, silent=False):
        """Auto-save diary content without closing window"""
        if self.is_saving:
            return
            
        mood = self.mood_var.get()
        thoughts = self.thoughts_text.get("1.0", tk.END).strip()
        
        content = self.build_diary_content(mood, thoughts)
        
        # Skip if content hasn't changed
        if content == self.last_saved_content:
            return
        
        self.is_saving = True
        if not silent:
            self.status_label.config(text="保存中...", fg="#f39c12")
            self.top.update()
            
        def _do_save():
            try:
                file_path = self.get_file_path()
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                self.last_saved_content = content
                if not silent:
                    self.top.after(0, lambda: self.status_label.config(text="已自动保存", fg="#27ae60"))
                    # Clear status after 2 seconds
                    self.top.after(2000, lambda: self.status_label.config(text=""))
            except Exception as e:
                error_msg = f"保存失败: {str(e)[:30]}"
                print(f"Error auto-saving diary: {e}")
                if not silent:
                    self.top.after(0, lambda: self.status_label.config(text=error_msg, fg="#e74c3c"))
            finally:
                self.is_saving = False

        threading.Thread(target=_do_save, daemon=True).start()
    
    def save(self):
        """Manual save and close window"""
        if self.is_saving:
            return
            
        mood = self.mood_var.get()
        thoughts = self.thoughts_text.get("1.0", tk.END).strip()
        
        content = self.build_diary_content(mood, thoughts)
        
        self.is_saving = True
        self.status_label.config(text="保存中...", fg="#f39c12")
        self.top.update()
        
        def _do_save():
            try:
                file_path = self.get_file_path()
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                self.last_saved_content = content
                self.top.after(0, lambda: self.status_label.config(text="已保存", fg="#27ae60"))
                time.sleep(0.3)  # Brief delay to show success message
                self.top.after(0, self.top.destroy)
            except Exception as e:
                error_msg = f"保存失败: {str(e)[:30]}"
                print(f"Error saving diary: {e}")
                self.top.after(0, lambda: self.status_label.config(text=error_msg, fg="#e74c3c"))
            finally:
                self.is_saving = False

        threading.Thread(target=_do_save, daemon=True).start()
            
    def load(self):
        """Load existing diary content"""
        path = self.get_file_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                    
                mood, thoughts = self.parse_diary_content(content)
                self.update_editor_mode()
                        
                self.select_mood(mood)
                self.thoughts_text.insert("1.0", thoughts)
                
                # Initialize last_saved_content to prevent unnecessary auto-save on load
                self.last_saved_content = self.build_diary_content(mood, thoughts)
            except Exception as e:
                print(f"Error loading diary: {e}")
                self.last_saved_content = ""
        else:
            self.update_editor_mode()
            self.last_saved_content = ""

class DesktopWidget:
    def __init__(self, root):
        self.root = root
        self.root.title("桌面小组件")
        
        # Configure window style
        self.root.overrideredirect(True)  # Frameless
        self.root.attributes('-topmost', False)  # Normal stacking
        self.root.attributes('-alpha', 0.85)  # Transparency
        
        # Dimensions
        self.default_width = 320
        self.base_height = 120
        self.calendar_height = 320 # Increased to ensure all weeks fit
        self.input_height = 80
        
        # Set geometry (width x height + x_offset + y_offset)
        screen_width = self.root.winfo_screenwidth()
        self.x_pos = screen_width - self.default_width - 40
        self.y_pos = 40
        self.root.geometry(f"{self.default_width}x{self.base_height}+{self.x_pos}+{self.y_pos}")
        
        # Styling
        self.bg_color = "#2c3e50"
        self.text_color = "#ecf0f1"
        self.author_color = "#bdc3c7"
        self.input_bg = "#34495e"
        
        # Calendar Styling - Softened High Contrast
        self.cal_bg = self.bg_color
        self.cal_text = "#ecf0f1"
        self.cal_btn_bg = "#ecf0f1" # Soft white/light gray
        self.cal_btn_text = "#2c3e50" # Dark Blue
        self.cal_header_bg = "#34495e"
        self.cal_header_text = "#ecf0f1"
        
        self.frame = tk.Frame(root, bg=self.bg_color, highlightthickness=0)
        self.frame.pack(fill=tk.BOTH, expand=True)
        
        # Calendar State
        self.show_calendar = True # Default expanded
        self.cal_date = datetime.now()
        self.cal_year = self.cal_date.year
        self.cal_month = self.cal_date.month
        
        # State Management
        self.mode = "QUOTE" # QUOTE, QUESTION, AI_ANSWER
        self.current_question = ""

        self.today_btn = tk.Label(self.frame, text="今天", bg="#16a34a", fg="white", cursor="hand2", font=("Helvetica", 10, "bold"), padx=8, pady=3)
        self.today_btn.bind("<Button-1>", lambda e: self.open_today_diary())
        self.today_btn.place(x=10, y=6, anchor="nw")

        self.cal_btn = tk.Label(self.frame, text="📅", bg=self.bg_color, fg=self.text_color, cursor="hand2", font=("Helvetica", 16))
        self.cal_btn.bind("<Button-1>", lambda e: self.toggle_calendar())
        self.cal_btn.place(relx=1.0, x=-10, y=5, anchor="ne")
        self.cal_btn.lift() # Ensure it is on top
        self.today_btn.lift()
        
        # Calendar Frame at top
        self.cal_frame = tk.Frame(self.frame, bg=self.bg_color)
        
        if self.show_calendar:
             self.render_calendar()
             self.cal_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(25, 5))
        
        # Content area below calendar - for quote/question
        self.content_frame = tk.Frame(self.frame, bg=self.bg_color)
        self.content_frame.pack(fill=tk.X, padx=5, pady=5)

        self.date_label = tk.Label(
            self.content_frame,
            text=datetime.now().strftime("%Y-%m-%d"),
            font=("Helvetica", 10),
            bg=self.bg_color,
            fg="#93c5fd",
            justify="left"
        )
        self.date_label.pack(pady=(0, 2), padx=10, anchor="w")
        
        self.quote_label = tk.Label(
            self.content_frame, 
            text="加载中...", 
            font=("Helvetica", 12, "bold"), 
            wraplength=280, 
            bg=self.bg_color, 
            fg=self.text_color,
            justify="left"
        )
        self.quote_label.pack(pady=(5, 5), padx=10, anchor="w")
        
        self.author_label = tk.Label(
            self.content_frame, 
            text="", 
            font=("Helvetica", 10, "italic"), 
            bg=self.bg_color, 
            fg=self.author_color
        )
        self.author_label.pack(pady=(0, 5), padx=10, anchor="e")
        
        # Update geometry
        self.update_geometry()

        # Question Input Area (Hidden by default)
        self.input_frame = tk.Frame(self.frame, bg=self.bg_color)
        
        # Input label
        self.input_label = tk.Label(
            self.input_frame,
            text="你的回答：",
            bg=self.bg_color,
            fg=self.author_color,
            font=("Helvetica", 10)
        )
        self.input_label.pack(anchor="w", padx=10, pady=(5, 2))
        
        # Input buttons (Labels as buttons for better visibility on macOS)
        self.reply_btn = tk.Label(self.input_frame, text="✍️ 点击输入回答", bg="#27ae60", fg="white", font=("Helvetica", 11, "bold"), cursor="hand2", pady=8)
        self.reply_btn.pack(fill=tk.X, padx=10, pady=(5, 2))
        self.reply_btn.bind("<Button-1>", lambda e: self.open_answer_dialog())
        
        self.pass_btn = tk.Label(self.input_frame, text="🤖 AI 来回答", bg="#3498db", fg="white", font=("Helvetica", 11, "bold"), cursor="hand2", pady=8)
        self.pass_btn.pack(fill=tk.X, padx=10, pady=5)
        self.pass_btn.bind("<Button-1>", lambda e: self.pass_question())
        
        # AI Answer Display Area (Hidden by default)
        self.ai_answer_frame = tk.Frame(self.frame, bg=self.bg_color)
        
        self.ai_answer_label = tk.Label(
            self.ai_answer_frame,
            text="AI 回应：",
            bg=self.bg_color,
            fg="#f39c12",
            font=("Helvetica", 10, "bold")
        )
        self.ai_answer_label.pack(anchor="w", padx=10, pady=(5, 2))
        
        self.ai_answer_text = tk.Text(
            self.ai_answer_frame,
            bg=self.input_bg,
            fg=self.text_color,
            font=("Helvetica", 11),
            height=4,
            wrap=tk.WORD,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground="#3498db"
        )
        self.ai_answer_text.pack(fill=tk.X, padx=10, pady=5)
        self.ai_answer_text.config(state=tk.DISABLED)
        
        self.dismiss_btn = tk.Label(
            self.ai_answer_frame, 
            text="✖ 关闭", 
            bg="#95a5a6", 
            fg="white", 
            font=("Helvetica", 10),
            cursor="hand2",
            pady=5
        )
        self.dismiss_btn.bind("<Button-1>", lambda e: self.return_to_quote_mode())
        self.dismiss_btn.pack(pady=5, fill=tk.X, padx=10)

        # Load Data
        self.quotes = []
        self.load_quotes()
        self.update_quote()
        
        # Make draggable
        self.frame.bind("<Button-1>", self.start_move)
        self.frame.bind("<B1-Motion>", self.do_move)
        
        # Click to refresh (only in Quote mode)
        self.quote_label.bind("<Button-1>", self.on_content_click)
        
        # Close button
        self.frame.bind("<Button-3>", lambda e: root.quit())
        
        # Timers
        self.root.after(QUOTE_INTERVAL_MS, self.auto_update_quote)
        self.root.after(QUESTION_INTERVAL_MS, self.trigger_question_mode)
        self.root.after(60000, self.check_date_change) # Check date every minute

    def check_date_change(self):
        """Check if the date has changed and update calendar if necessary."""
        now = datetime.now()
        self.date_label.config(text=now.strftime("%Y-%m-%d"))
        if self.show_calendar:
            # If we are viewing the current month, refresh to update the 'today' highlight
            if self.cal_year == now.year and self.cal_month == now.month:
                 self.render_calendar()
        
        self.root.after(60000, self.check_date_change)

    def update_geometry(self):
        height = 60  # Base for content area (quote/question)
        
        if self.show_calendar:
            height += self.calendar_height
            
        if self.mode == "QUESTION":
            height += self.input_height + 40  # Extra space for input
        elif self.mode == "AI_ANSWER":
            height += 130  # Space for AI answer display
        else:
            height += 30  # Space for author label in quote mode
            
        # Get current position
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        
        # If window hasn't been shown yet, use initial pos
        if x == 0 and y == 0:
            x = self.x_pos
            y = self.y_pos
            
        self.root.geometry(f"{self.default_width}x{height}+{x}+{y}")

    def load_quotes(self):
        try:
            csv_path = os.path.join(os.path.dirname(__file__), "quotes.csv")
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader, None)  # Skip header
                for row in reader:
                    if len(row) >= 3:
                        self.quotes.append({"content": row[1], "author": row[2]})
        except Exception as e:
            self.quotes = [{"content": f"读取金句失败：{e}", "author": "系统"}]

    def update_quote(self):
        if not self.quotes:
            return
        
        quote = random.choice(self.quotes)
        self.quote_label.config(text=quote["content"])
        self.author_label.config(text=f"— {quote['author']}")

    def auto_update_quote(self):
        if self.mode == "QUOTE":
            self.update_quote()
        self.root.after(QUOTE_INTERVAL_MS, self.auto_update_quote)

    def trigger_question_mode(self):
        """Switch to Question Mode"""
        self.mode = "QUESTION"
        
        # Hide AI answer frame if visible
        self.ai_answer_frame.pack_forget()
        
        # Update UI - hide author, show input area after content
        self.author_label.pack_forget()
        self.input_frame.pack(fill=tk.X, padx=5, pady=5, after=self.content_frame)
        
        # Resize window
        self.update_geometry()
        
        self.quote_label.config(text="💭 正在生成今日提问...")
        self.input_label.config(text="你的回答：", fg=self.author_color)
        
        # Fetch question
        threading.Thread(target=self.fetch_and_show_question, daemon=True).start()
        
        # Reschedule next question
        self.root.after(QUESTION_INTERVAL_MS, self.trigger_question_mode)

    def fetch_and_show_question(self):
        q = AIService.get_profound_question()
        self.current_question = q
        # Update UI in main thread
        self.root.after(0, lambda: self.quote_label.config(text=q))

    def open_answer_dialog(self):
        """Opens a dialog to answer the question (fixes focus issues on macOS)"""
        if hasattr(self, 'answer_dialog') and self.answer_dialog.winfo_exists():
            self.answer_dialog.destroy()
            
        self.answer_dialog = tk.Toplevel(self.root)
        self.answer_dialog.title("回答这个问题")
        
        # Position near the widget
        x = self.root.winfo_x()
        y = self.root.winfo_y() + self.root.winfo_height() + 10
        self.answer_dialog.geometry(f"350x200+{x}+{y}")
        self.answer_dialog.configure(bg=self.bg_color)
        
        tk.Label(self.answer_dialog, text="你的回答：", bg=self.bg_color, fg=self.author_color, font=("Helvetica", 10)).pack(anchor="w", padx=10, pady=(10, 5))
        
        entry = tk.Text(self.answer_dialog, height=5, font=("Helvetica", 12), wrap=tk.WORD)
        entry.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        entry.focus_set()
        
        btn_frame = tk.Frame(self.answer_dialog, bg=self.bg_color)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        def on_submit():
            content = entry.get("1.0", tk.END).strip()
            if content:
                self.submit_answer(content)
                self.answer_dialog.destroy()
                
        submit_btn = self.create_clickable_label(btn_frame, "提交", on_submit, "#27ae60", fg="black")
        submit_btn.pack(side=tk.RIGHT)
        cancel_btn = self.create_clickable_label(btn_frame, "取消", self.answer_dialog.destroy, "#95a5a6", fg="black")
        cancel_btn.pack(side=tk.RIGHT, padx=5)

    def submit_answer(self, answer):
        if not answer:
            return
            
        # Save record
        self.save_record(self.current_question, answer, "用户")
        
        # Show feedback
        self.quote_label.config(text="✓ 已保存你的回答")
        self.input_label.config(text="已记录", fg="#27ae60")
        
        # Return to quote mode after delay
        self.root.after(1500, self.return_to_quote_mode)
        
        # Reset input label text after returning
        self.root.after(1600, lambda: self.input_label.config(text="你的回答：", fg=self.author_color))

    def pass_question(self):
        self.mode = "AI_ANSWER"
        self.input_frame.pack_forget()  # Hide input
        
        # Show AI answer frame after content
        self.ai_answer_frame.pack(fill=tk.X, padx=5, pady=5, after=self.content_frame)
        
        # Update AI answer text area
        self.ai_answer_text.config(state=tk.NORMAL)
        self.ai_answer_text.delete("1.0", tk.END)
        self.ai_answer_text.insert("1.0", "AI 正在生成回应...")
        self.ai_answer_text.config(state=tk.DISABLED)
        
        # Resize window
        self.update_geometry()
        
        threading.Thread(target=self.fetch_and_show_answer, daemon=True).start()

    def fetch_and_show_answer(self):
        ans = AIService.get_ai_answer(self.current_question)
        
        # Save AI answer
        self.save_record(self.current_question, ans, "AI")
        
        def show_ui():
            # Update the AI answer display area
            self.ai_answer_text.config(state=tk.NORMAL)
            self.ai_answer_text.delete("1.0", tk.END)
            self.ai_answer_text.insert("1.0", ans)
            self.ai_answer_text.config(state=tk.DISABLED)
            
        self.root.after(0, show_ui)

    def return_to_quote_mode(self):
        self.mode = "QUOTE"
        
        # Hide input and answer frames
        self.input_frame.pack_forget()
        self.ai_answer_frame.pack_forget()
            
        # Restore UI elements - author label in content_frame
        self.author_label.pack(pady=(0, 5), padx=10, anchor="e")
        
        self.update_geometry()
        self.update_quote()

    def on_content_click(self, event):
        if self.mode == "QUOTE":
            self.update_quote()
        elif self.mode == "AI_ANSWER":
            # Click to dismiss AI answer
            self.return_to_quote_mode()

    def save_record(self, question, answer, source):
        # Save to CSV
        file_path = os.path.join(os.path.dirname(__file__), "journal.csv")
        file_exists = os.path.isfile(file_path)
        try:
            with open(file_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["时间", "问题", "回答", "来源"])
                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), question, answer, source])
        except Exception as e:
            print(f"Error saving record: {e}")

        # Save to Markdown
        try:
            today_str = datetime.now().strftime("%Y-%m-%d")
            md_dir = os.path.join(os.path.dirname(__file__), "journals")
            if not os.path.exists(md_dir):
                os.makedirs(md_dir)
            
            md_path = os.path.join(md_dir, f"{today_str}.md")
            
            # If file doesn't exist, create it with a header
            if not os.path.exists(md_path):
                with open(md_path, "w", encoding="utf-8") as f:
                    f.write(f"# 提问记录 - {today_str}\n\n")
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            with open(md_path, "a", encoding="utf-8") as f:
                f.write(f"### [{timestamp}] AI 提问\n")
                f.write(f"**问题：** {question}\n\n")
                f.write(f"**回答（{source}）：** {answer}\n\n")
                f.write("---\n\n")
        except Exception as e:
            print(f"Error saving MD record: {e}")

    def start_move(self, event):
        self.x = event.x
        self.y = event.y

    def do_move(self, event):
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def toggle_calendar(self):
        self.show_calendar = not self.show_calendar
        if self.show_calendar:
            self.render_calendar()
            # Repack in correct order: calendar first, then content
            self.cal_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(25, 5), before=self.content_frame)
        else:
            self.cal_frame.pack_forget()
        
        self.cal_btn.lift() # Ensure button stays on top after layout changes
        self.update_geometry()

    def render_calendar(self):
        for widget in self.cal_frame.winfo_children():
            widget.destroy()
            
        # Header
        header_frame = tk.Frame(self.cal_frame, bg=self.cal_bg)
        header_frame.pack(fill=tk.X, pady=5)
        
        prev_btn = tk.Button(header_frame, text="<", command=self.prev_month,
                             bg=self.cal_btn_bg, fg=self.cal_btn_text, relief="flat",
                             highlightbackground=self.cal_bg)
        prev_btn.pack(side=tk.LEFT, padx=5)
        
        label = tk.Label(header_frame, text=f"{self.cal_year} 年 {self.cal_month} 月",
                         bg=self.cal_bg, fg=self.cal_text, font=("Helvetica", 10, "bold"))
        label.pack(side=tk.LEFT, expand=True)
        
        next_btn = tk.Button(header_frame, text=">", command=self.next_month,
                             bg=self.cal_btn_bg, fg=self.cal_btn_text, relief="flat",
                             highlightbackground=self.cal_bg)
        next_btn.pack(side=tk.RIGHT, padx=5)
        
        # Days Grid
        days_frame = tk.Frame(self.cal_frame, bg=self.cal_bg)
        days_frame.pack(fill=tk.BOTH, expand=True)
        
        days = ["一", "二", "三", "四", "五", "六", "日"]
        for i, day in enumerate(days):
            lbl = tk.Label(days_frame, text=day, bg=self.cal_bg, fg=self.author_color, font=("Helvetica", 8))
            lbl.grid(row=0, column=i, sticky="nsew")
            
        cal = calendar.monthcalendar(self.cal_year, self.cal_month)
        today = datetime.now()
        
        for r, week in enumerate(cal):
            for c, day in enumerate(week):
                if day != 0:
                    is_today = (self.cal_year == today.year and 
                                self.cal_month == today.month and 
                                day == today.day)
                    
                    bg_col = "#f39c12" if is_today else self.cal_btn_bg
                    fg_col = "white" if is_today else self.cal_btn_text
                    
                    btn = tk.Label(days_frame, text=str(day),
                                   bg=bg_col, fg=fg_col,
                                   font=("Helvetica", 10),
                                   cursor="hand2")
                    btn.bind("<Button-1>", lambda e, d=day: self.open_diary(d))
                    
                    # Add some padding/visual separation
                    btn.grid(row=r+1, column=c, sticky="nsew", padx=2, pady=2, ipady=5)
        
        # Configure grid weights
        for i in range(7):
            days_frame.columnconfigure(i, weight=1)
            
    def prev_month(self):
        self.cal_month -= 1
        if self.cal_month == 0:
            self.cal_month = 12
            self.cal_year -= 1
        self.render_calendar()
        
    def next_month(self):
        self.cal_month += 1
        if self.cal_month == 13:
            self.cal_month = 1
            self.cal_year += 1
        self.render_calendar()
        
    def open_diary(self, day):
        date_str = f"{self.cal_year}-{self.cal_month:02d}-{day:02d}"
        DiaryWindow(self.root, date_str, self.bg_color, self.text_color, self.input_bg)

    def open_today_diary(self):
        today = datetime.now()
        self.cal_year = today.year
        self.cal_month = today.month
        if self.show_calendar:
            self.render_calendar()
        self.open_diary(today.day)

if __name__ == "__main__":
    root = tk.Tk()
    
    # macOS Dock Icon Hiding
    try:
        from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
        # Set activation policy to accessory to hide from Dock and App Switcher
        NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    except ImportError:
        pass

    app = DesktopWidget(root)
    root.mainloop()
