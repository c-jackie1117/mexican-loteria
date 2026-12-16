# From Uiverse.io by Javierrocadev - https://uiverse.io/Javierrocadev/funny-cobra-5
# MIT License, Copyright (c) Javierrocadev (Javier Roca)
# Adapted for Python Tkinter desktop GUI (click-to-reveal + rounded card corners)

import glob
import os
import random
import sys
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageDraw, ImageOps, ImageTk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARDS_DIR = os.path.join(BASE_DIR, "card_deck")
UI_DIR = os.path.join(BASE_DIR, "loteria_ui_assets")
TXT_FILE = os.path.join(BASE_DIR, "cartas.txt")
REVEAL_DELAY_MS = 6000
FLIP_STEPS = 8
FLIP_FRAME_MS = 15
BG_COLOR = "#FDE98D"

# Base sizes in pixels. Everything is multiplied by one scale factor,
# so proportions stay the same at every window size.
CARD_BASE_H = 400
BANNER_BOX = (360, 180)
BIG_BTN_BOX = (180, 70)
SMALL_BTN_BOX = (74, 70)
LIST_W = 390
GAP = 24


class LoteriaApp:
    def __init__(self, root):
        self.root = root
        root.title("Lotería Mexicana - Host Panel")
        root.configure(bg=BG_COLOR)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        win_w, win_h = int(sw * 0.92), int(sh * 0.86)
        root.geometry(f"{win_w}x{win_h}")
        root.minsize(640, 420)

        self.is_fullscreen = False
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self.exit_fullscreen)

        self.cartas = self.load_cartas()
        self.load_sources()

        self.deck = []
        self.current_trio = []
        self.called = {}
        self.revealed_flags = [False] * 3
        self.animating_slots = [False] * 3
        self.reveal_index = 0
        self.is_paused = False
        self.is_dealing = False
        self.after_id = None
        self.resize_id = None
        self.game_id = 0
        self.scale = None
        self._anim_frames = {}

        self.build_ui()
        self.apply_scale(win_w, win_h)
        root.bind("<Configure>", self.on_resize)
        self.start_new_game()

    # ---------- window ----------
    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def exit_fullscreen(self, event=None):
        self.is_fullscreen = False
        self.root.attributes("-fullscreen", False)

    def on_resize(self, event):
        if event.widget is not self.root:
            return
        if self.resize_id:
            self.root.after_cancel(self.resize_id)
        self.resize_id = self.root.after(
            150, lambda: self.apply_scale(self.root.winfo_width(), self.root.winfo_height())
        )

    # ---------- loading ----------
    def load_cartas(self):
        if not os.path.exists(TXT_FILE):
            raise FileNotFoundError(f"Could not find {TXT_FILE} in the current folder.")
        with open(TXT_FILE, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        if len(lines) != 54:
            raise ValueError(f"Expected 54 cards in {TXT_FILE}, found {len(lines)}.")
        return lines

    def open_rgba(self, path):
        if not os.path.exists(path):
            raise FileNotFoundError(f"Could not find {path}.")
        with Image.open(path) as im:
            return im.convert("RGBA")

    def load_sources(self):
        """Keeps the original images so every resize stays sharp."""
        self.back_src = self.open_rgba(os.path.join(CARDS_DIR, "card_back.jpg"))
        self.card_src = {}
        for num in range(1, 55):
            matches = glob.glob(os.path.join(CARDS_DIR, f"{num:02d}_*.jpg"))
            if not matches:
                raise FileNotFoundError(f"Missing image for card #{num:02d} in {CARDS_DIR}/")
            self.card_src[num] = self.open_rgba(matches[0])

        # Use the artwork's own shape so cards are never stretched
        w, h = self.card_src[1].size
        self.card_ratio = w / h

        self.ui_src = {
            name: self.open_rgba(os.path.join(UI_DIR, filename))
            for name, filename in {
                "banner": "banner_loteria.png",
                "shuffle": "btn_shuffle.png",
                "reset": "btn_reset.png",
                "pause": "btn_pause.png",
                "play": "btn_play.png",
            }.items()
        }

    # ---------- scaled images ----------
    def round_card(self, img):
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, img.width - 1, img.height - 1], radius=max(4, img.width // 25), fill=255
        )
        out = Image.new("RGB", img.size, BG_COLOR)
        out.paste(img, (0, 0), mask)
        return out

    def card_pil(self, num):
        """Card face (or back when num is 0) at the current size, cached."""
        if num not in self.pil_cache:
            size = (self.card_w, self.card_h)
            if num == 0:
                img = ImageOps.fit(self.back_src, size, Image.Resampling.LANCZOS)
            else:
                border = max(3, self.card_w // 45)
                inner = ImageOps.pad(
                    self.card_src[num],
                    (size[0] - 2 * border, size[1] - 2 * border),
                    Image.Resampling.LANCZOS,
                    color="white",
                )
                img = Image.new("RGBA", size, "white")
                img.alpha_composite(inner, (border, border))
            self.pil_cache[num] = self.round_card(img)
        return self.pil_cache[num]

    def card_photo(self, num):
        if num not in self.photo_cache:
            self.photo_cache[num] = ImageTk.PhotoImage(self.card_pil(num))
        return self.photo_cache[num]

    def ui_photo(self, name, box):
        size = (self.px(box[0]), self.px(box[1]))
        img = ImageOps.contain(self.ui_src[name], size, Image.Resampling.LANCZOS)
        bg = Image.new("RGBA", img.size, BG_COLOR)
        return ImageTk.PhotoImage(Image.alpha_composite(bg, img))

    # ---------- layout ----------
    def px(self, value):
        return max(1, int(value * self.scale))

    def font(self, size, style="normal"):
        # A negative size means pixels, so text scales the same as the images
        return ("Arial", -max(9, self.px(size)), style)

    def build_ui(self):
        self.main = tk.Frame(self.root, bg=BG_COLOR)
        self.main.place(relx=0.5, rely=0.5, anchor="center")

        self.banner_lbl = tk.Label(self.main, bg=BG_COLOR, bd=0)
        self.banner_lbl.grid(row=0, column=0)

        cards = tk.Frame(self.main, bg=BG_COLOR)
        cards.grid(row=1, column=0)
        self.card_cols, self.card_slots, self.card_labels = [], [], []
        for i in range(3):
            col = tk.Frame(cards, bg=BG_COLOR)
            col.grid(row=0, column=i, sticky="n")
            img_lbl = tk.Label(col, bg=BG_COLOR, bd=0, cursor="hand2")
            img_lbl.pack()
            img_lbl.bind("<Button-1>", lambda event, idx=i: self.on_card_click(idx))
            txt_lbl = tk.Label(col, bg=BG_COLOR, fg="#111111", height=2)
            txt_lbl.pack()
            self.card_cols.append(col)
            self.card_slots.append(img_lbl)
            self.card_labels.append(txt_lbl)

        self.status_label = tk.Label(self.main, bg=BG_COLOR, fg="#333333")
        self.status_label.grid(row=2, column=0)

        btns = tk.Frame(self.main, bg=BG_COLOR)
        btns.grid(row=3, column=0)
        self.buttons = []
        for i, command in enumerate((self.deal_next_three, self.toggle_pause, self.confirm_reset)):
            btn = tk.Button(
                btns, bg=BG_COLOR, activebackground=BG_COLOR, bd=0,
                highlightthickness=0, cursor="hand2", command=command,
            )
            btn.grid(row=0, column=i)
            self.buttons.append(btn)
        self.shuffle_btn, self.pause_btn, self.reset_btn = self.buttons

        # Card list sits beside the three cards, at the same height
        self.list_title = tk.Label(self.main, text="Cartas", bg=BG_COLOR, fg="#111111")
        self.list_title.grid(row=0, column=1, sticky="s")
        self.board = tk.Canvas(
            self.main, bg=BG_COLOR, highlightthickness=2, highlightbackground="#000000"
        )
        self.board.grid(row=1, column=1, sticky="n")

    def apply_scale(self, win_w, win_h):
        base_card_w = CARD_BASE_H * self.card_ratio
        design_w = 3 * (base_card_w + GAP) + LIST_W + 3 * GAP
        design_h = BANNER_BOX[1] + CARD_BASE_H + 70 + 30 + BIG_BTN_BOX[1] + 40
        scale = max(0.3, min(win_w / design_w, win_h / design_h))
        if self.scale is not None and abs(scale - self.scale) < 0.01:
            return

        self.scale = scale
        self.card_h = self.px(CARD_BASE_H)
        self.card_w = max(8, int(self.card_h * self.card_ratio))
        self.pil_cache, self.photo_cache = {}, {}
        self.ui_images = {
            "banner": self.ui_photo("banner", BANNER_BOX),
            "shuffle": self.ui_photo("shuffle", BIG_BTN_BOX),
            "reset": self.ui_photo("reset", BIG_BTN_BOX),
            "pause": self.ui_photo("pause", SMALL_BTN_BOX),
            "play": self.ui_photo("play", SMALL_BTN_BOX),
        }

        self.banner_lbl.config(image=self.ui_images["banner"])
        self.shuffle_btn.config(image=self.ui_images["shuffle"])
        self.reset_btn.config(image=self.ui_images["reset"])
        self.pause_btn.config(image=self.ui_images["play" if self.is_paused else "pause"])
        for btn in self.buttons:
            btn.grid_configure(padx=self.px(16))

        for i in range(3):
            self.card_cols[i].grid_configure(padx=self.px(GAP / 2))
            self.card_labels[i].config(font=self.font(24, "bold"), wraplength=self.card_w)
            shown = self.revealed_flags[i] and i < len(self.current_trio)
            num = int(self.current_trio[i].split(" ", 1)[0]) if shown else 0
            self.card_slots[i].config(image=self.card_photo(num))

        self.status_label.config(font=self.font(18, "italic"))
        self.list_title.config(font=self.font(30, "bold"))
        self.board.grid_configure(padx=(self.px(GAP), 0))
        self.draw_board()

    def draw_board(self):
        """54 cards in 3 columns of 18 rows."""
        self.board.delete("all")
        width, height = self.px(LIST_W), self.card_h
        self.board.config(width=width, height=height)
        for num in range(1, 55):
            col, row = divmod(num - 1, 18)
            name = self.called.get(num)
            self.board.create_text(
                self.px(10) + col * width / 3,
                (row + 0.5) * height / 18 + 2,
                anchor="w",
                text=f"{num}. {name or ''}",
                font=self.font(14, "bold" if name else "normal"),
                fill="#8B0000" if name else "#111111",
            )

    # ---------- game ----------
    def cancel_timer(self):
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def clear_cards(self):
        for i in range(3):
            self.card_slots[i].config(image=self.card_photo(0))
            self.card_labels[i].config(text="")

    def start_new_game(self):
        self.cancel_timer()
        self.game_id += 1  # stops flips left over from the previous game
        self.deck = random.sample(self.cartas, len(self.cartas))
        self.current_trio = []
        self.called = {}
        self.revealed_flags = [False] * 3
        self.animating_slots = [False] * 3
        self.is_paused = False
        self.is_dealing = False
        self.pause_btn.config(image=self.ui_images["pause"])
        self.clear_cards()
        self.draw_board()
        self.deal_next_three()

    def deal_next_three(self):
        if self.is_paused or self.is_dealing:
            return
        if not self.deck:
            self.status_label.config(text="¡Lotería! All 54 cards have been called.")
            return

        self.cancel_timer()
        self.is_dealing = True
        self.revealed_flags = [False] * 3
        self.animating_slots = [False] * 3
        self.clear_cards()
        self.current_trio = [self.deck.pop(0) for _ in range(min(3, len(self.deck)))]
        self.reveal_index = 0
        self.status_label.config(text="Click a card to flip it, or wait for auto-reveal.")
        self.schedule_next_auto_reveal()

    def schedule_next_auto_reveal(self):
        self.cancel_timer()
        if self.is_paused:
            return
        while self.reveal_index < len(self.current_trio) and self.revealed_flags[self.reveal_index]:
            self.reveal_index += 1
        if self.reveal_index < len(self.current_trio):
            self.after_id = self.root.after(
                REVEAL_DELAY_MS, lambda: self.reveal_card_slot(self.reveal_index)
            )
        else:
            self.finish_trio_if_ready()

    def on_card_click(self, slot_idx):
        if self.is_paused or slot_idx >= len(self.current_trio):
            return
        self.reveal_card_slot(slot_idx)

    def reveal_card_slot(self, slot_idx):
        if slot_idx >= len(self.current_trio) or self.revealed_flags[slot_idx]:
            return
        self.revealed_flags[slot_idx] = True
        self.animating_slots[slot_idx] = True

        carta = self.current_trio[slot_idx]
        num_str, name = carta.split(" ", 1)
        self.called[int(num_str)] = name
        self.draw_board()

        self._animate_flip(slot_idx, carta, int(num_str), 0, self.game_id)
        self.schedule_next_auto_reveal()

    def _animate_flip(self, slot_idx, carta, num, step, game_id):
        if game_id != self.game_id:
            return
        if step <= FLIP_STEPS * 2:
            ratio = max(0.06, abs(FLIP_STEPS - step) / FLIP_STEPS)
            source = self.card_pil(0 if step < FLIP_STEPS else num)
            new_w = max(1, int(self.card_w * ratio))
            frame = Image.new("RGB", source.size, BG_COLOR)
            frame.paste(
                source.resize((new_w, self.card_h), Image.Resampling.LANCZOS),
                ((self.card_w - new_w) // 2, 0),
            )
            self._anim_frames[slot_idx] = ImageTk.PhotoImage(frame)
            self.card_slots[slot_idx].config(image=self._anim_frames[slot_idx])
            self.root.after(
                FLIP_FRAME_MS,
                lambda: self._animate_flip(slot_idx, carta, num, step + 1, game_id),
            )
        else:
            self.card_slots[slot_idx].config(image=self.card_photo(num))
            self.card_labels[slot_idx].config(text=carta)
            self.animating_slots[slot_idx] = False
            self.finish_trio_if_ready()

    def finish_trio_if_ready(self):
        count = len(self.current_trio)
        if count and all(self.revealed_flags[:count]) and not any(self.animating_slots):
            self.cancel_timer()
            self.is_dealing = False
            if self.deck:
                text = f"Cards remaining: {len(self.deck)} — Click SHUFFLE for the next 3."
            else:
                text = "¡Lotería! All 54 cards have been called."
            self.status_label.config(text=text)

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.cancel_timer()
            self.pause_btn.config(image=self.ui_images["play"])
            self.status_label.config(text="PAUSED (¡Buenas!) — Press Play to resume.")
        else:
            self.pause_btn.config(image=self.ui_images["pause"])
            self.status_label.config(text=f"Resumed — {len(self.deck)} cards remaining.")
            self.schedule_next_auto_reveal()

    def confirm_reset(self):
        was_paused = self.is_paused
        if not was_paused:
            self.toggle_pause()
        if messagebox.askyesno("Reset Game", "Are you sure you want to reset the game?", icon="warning"):
            self.start_new_game()
        elif not was_paused:
            self.toggle_pause()


if __name__ == "__main__":
    # Stops Windows display scaling from blowing up or blurring the window
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    app = LoteriaApp(root)
    root.mainloop()
