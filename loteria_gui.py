# From Uiverse.io by Javierrocadev - https://uiverse.io/Javierrocadev/funny-cobra-5
# MIT License, Copyright (c) Javierrocadev (Javier Roca)
# Adapted for Python Tkinter desktop GUI (click-to-reveal + rounded card corners)

import glob
import os
import random
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageDraw, ImageTk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARDS_DIR = os.path.join(BASE_DIR, "card_deck")
UI_DIR = os.path.join(BASE_DIR, "loteria_ui_assets")
TXT_FILE = os.path.join(BASE_DIR, "cartas.txt")
REVEAL_DELAY_MS = 6000  # 6 seconds before auto-flipping next card (2s longer than 2000ms)
FLIP_STEPS = 8          # Smoothness of horizontal flip animation
FLIP_FRAME_MS = 15

BG_COLOR = "#FDE98D"
CARD_W, CARD_H = 500, 650
CORNER_RADIUS = 10

# Fonts sized for readability while fitting inside a card-height Cartas box
CARD_LABEL_FONT = ("Arial", 22, "bold")
STATUS_FONT = ("Arial", 16, "italic")
TRACKER_TITLE_FONT = ("Arial", 24, "bold")
TRACKER_ITEM_FONT = ("Arial", 12)
TRACKER_ITEM_ACTIVE_FONT = ("Arial", 12, "bold")


def make_rounded_card(pil_img, width, height, radius, bg_hex=BG_COLOR):
    """Resizes an image to (width, height), rounds its corners, and composites onto bg_hex."""
    base = pil_img.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)

    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, width - 1, height - 1], radius=radius, fill=255)

    rounded = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    rounded.paste(base, (0, 0), mask)

    bg = Image.new("RGBA", (width, height), bg_hex)
    return Image.alpha_composite(bg, rounded).convert("RGB")


class LoteriaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Lotería Mexicana - Host Panel")
        self.root.configure(bg=BG_COLOR)

        screen_w = max(640, self.root.winfo_screenwidth())
        screen_h = max(480, self.root.winfo_screenheight())
        win_w = int(screen_w * 0.92)
        win_h = int(screen_h * 0.90)
        self.root.geometry(f"{win_w}x{win_h}")

        # Allow toggling fullscreen with F11 and exiting fullscreen with Escape
        self.is_fullscreen = False
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.exit_fullscreen)

        self.cartas = self.load_cartas()
        self.deck = []
        self.current_trio = []
        self.revealed_flags = [False, False, False]
        self.animating_slots = [False, False, False]
        self.reveal_index = 0
        self.is_paused = False
        self.is_dealing = False
        self.after_id = None

        # Store raw PIL images so flip animations can scale width smoothly
        self.card_back_pil = self.load_card_back_pil()
        self.card_pils = self.load_card_pils()
        self.card_back_img = ImageTk.PhotoImage(self.card_back_pil)
        self.card_images = {num: ImageTk.PhotoImage(pil) for num, pil in self.card_pils.items()}
        self.ui_images = self.load_ui_images()

        # Keep references to animated intermediate PhotoImages so GC never drops them
        self._anim_frames = {}

        self.build_ui()
        self.start_new_game(auto_deal=True)

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def exit_fullscreen(self, event=None):
        if self.is_fullscreen:
            self.is_fullscreen = False
            self.root.attributes("-fullscreen", False)

    def load_cartas(self):
        if not os.path.exists(TXT_FILE):
            raise FileNotFoundError(f"Could not find {TXT_FILE} in the current folder.")
        with open(TXT_FILE, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        if len(lines) != 54:
            raise ValueError(f"Expected 54 cards in {TXT_FILE}, found {len(lines)}.")
        return lines

    def load_card_back_pil(self):
        path = os.path.join(CARDS_DIR, "card_back.jpg")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Could not find {path}.")
        with Image.open(path) as im:
            return make_rounded_card(im, CARD_W, CARD_H, CORNER_RADIUS, BG_COLOR)

    def load_card_pils(self):
        pils = {}
        for num in range(1, 55):
            matches = glob.glob(os.path.join(CARDS_DIR, f"{num:02d}_*.jpg"))
            if not matches:
                raise FileNotFoundError(f"Missing image for card #{num:02d} in {CARDS_DIR}/")
            with Image.open(matches[0]) as im:
                inner = im.convert("RGB").resize((CARD_W - 14, CARD_H - 14), Image.Resampling.LANCZOS)
                framed = Image.new("RGB", (CARD_W, CARD_H), "white")
                framed.paste(inner, (7, 7))
                pils[num] = make_rounded_card(framed, CARD_W, CARD_H, CORNER_RADIUS, BG_COLOR)
        return pils

    def load_fit_ui(self, filename, max_w, max_h):
        path = os.path.join(UI_DIR, filename)
        if not os.path.exists(path):
            raise FileNotFoundError(f"Could not find UI asset {path}.")
        img = Image.open(path).convert("RGBA")
        img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
        bg = Image.new("RGBA", img.size, BG_COLOR)
        composited = Image.alpha_composite(bg, img).convert("RGB")
        return ImageTk.PhotoImage(composited)

    def load_ui_images(self):
        return {
            "banner": self.load_fit_ui("banner_loteria.png", 460, 255),
            "shuffle": self.load_fit_ui("btn_shuffle.png", 210, 82),
            "reset": self.load_fit_ui("btn_reset.png", 210, 82),
            "pause": self.load_fit_ui("btn_pause.png", 86, 82),
            "play": self.load_fit_ui("btn_play.png", 86, 82),
        }

    def build_ui(self):
        # Scrollable outer canvas fallback for small windows
        outer_canvas = tk.Canvas(self.root, bg=BG_COLOR, highlightthickness=0, bd=0)
        v_scroll = tk.Scrollbar(self.root, orient="vertical", command=outer_canvas.yview)
        h_scroll = tk.Scrollbar(self.root, orient="horizontal", command=outer_canvas.xview)
        outer_canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        v_scroll.pack(side="right", fill="y")
        h_scroll.pack(side="bottom", fill="x")
        outer_canvas.pack(side="left", fill="both", expand=True)

        main_frame = tk.Frame(outer_canvas, bg=BG_COLOR)
        canvas_window = outer_canvas.create_window((0, 0), window=main_frame, anchor="nw")

        def _on_frame_configure(event):
            outer_canvas.configure(scrollregion=outer_canvas.bbox("all"))

        def _on_canvas_configure(event):
            req_w = main_frame.winfo_reqwidth()
            req_h = main_frame.winfo_reqheight()
            new_w = max(event.width, req_w)
            new_h = max(event.height, req_h)
            outer_canvas.itemconfigure(canvas_window, width=new_w, height=new_h)

        main_frame.bind("<Configure>", _on_frame_configure)
        outer_canvas.bind("<Configure>", _on_canvas_configure)

        outer_canvas.bind_all(
            "<MouseWheel>",
            lambda e: outer_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
        )

        left_frame = tk.Frame(main_frame, bg=BG_COLOR)
        left_frame.pack(side="left", fill="both", expand=True, padx=(20, 10), pady=8)

        right_frame = tk.Frame(main_frame, bg=BG_COLOR)
        right_frame.pack(side="right", fill="y", expand=False, padx=(10, 18), pady=6)

        # --- TITLE BANNER ---
        banner_lbl = tk.Label(
            left_frame,
            image=self.ui_images["banner"],
            bg=BG_COLOR,
            bd=0,
        )
        banner_lbl.pack(pady=(0, 6))

        # --- 3-CARD CENTER DISPLAY (CLICK TO REVEAL) ---
        cards_frame = tk.Frame(left_frame, bg=BG_COLOR)
        cards_frame.pack(pady=2)

        self.card_slots = []
        self.card_labels = []
        for i in range(3):
            col = tk.Frame(cards_frame, bg=BG_COLOR)
            col.grid(row=0, column=i, padx=14)

            img_lbl = tk.Label(
                col,
                image=self.card_back_img,
                bg=BG_COLOR,
                bd=0,
                highlightthickness=0,
                cursor="hand2",
            )
            img_lbl.pack()
            img_lbl.bind("<Button-1>", lambda event, idx=i: self.on_card_click(idx))

            txt_lbl = tk.Label(
                col,
                text="",
                font=CARD_LABEL_FONT,
                bg=BG_COLOR,
                fg="#111111",
                height=2,
            )
            txt_lbl.pack(pady=(4, 0))

            self.card_slots.append(img_lbl)
            self.card_labels.append(txt_lbl)

        self.status_label = tk.Label(
            left_frame,
            text="Press SHUFFLE to deal 3 cards (click any card to flip & reveal)",
            font=STATUS_FONT,
            bg=BG_COLOR,
            fg="#333333",
        )
        self.status_label.pack(pady=(2, 6))

        # --- IMAGE BUTTONS ---
        btn_frame = tk.Frame(left_frame, bg=BG_COLOR)
        btn_frame.pack(pady=2)

        self.shuffle_btn = tk.Button(
            btn_frame,
            image=self.ui_images["shuffle"],
            bg=BG_COLOR,
            activebackground=BG_COLOR,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            command=self.deal_next_three,
        )
        self.shuffle_btn.grid(row=0, column=0, padx=18)

        self.pause_btn = tk.Button(
            btn_frame,
            image=self.ui_images["pause"],
            bg=BG_COLOR,
            activebackground=BG_COLOR,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            command=self.toggle_pause,
        )
        self.pause_btn.grid(row=0, column=1, padx=18)

        self.reset_btn = tk.Button(
            btn_frame,
            image=self.ui_images["reset"],
            bg=BG_COLOR,
            activebackground=BG_COLOR,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            command=self.confirm_reset,
        )
        self.reset_btn.grid(row=0, column=2, padx=18)

        # --- RIGHT SIDEBAR: 'CARTAS' BOARD WRAPPED TO CARD HEIGHT ---
        tk.Label(
            right_frame,
            text="Cartas",
            font=TRACKER_TITLE_FONT,
            bg=BG_COLOR,
            fg="#111111",
        ).pack(pady=(0, 3))

        # Lock the box height to CARD_H so it matches a single card's height
        board_box = tk.Frame(
            right_frame,
            bg=BG_COLOR,
            bd=2,
            relief="solid",
            padx=10,
            pady=6,
            height=CARD_H,
        )
        board_box.pack(fill="x", expand=False)
        board_box.pack_propagate(False)

        # Wrap all 54 cards across 3 columns (18 rows each) inside the CARD_H box
        rows_per_col = 18
        self.tracker_labels = {}
        for num in range(1, 55):
            idx = num - 1
            col = idx // rows_per_col
            row = idx % rows_per_col
            lbl = tk.Label(
                board_box,
                text=f"{num}.",
                font=TRACKER_ITEM_FONT,
                bg=BG_COLOR,
                fg="#111111",
                anchor="w",
                width=16,
                pady=0,
            )
            lbl.grid(row=row, column=col, sticky="w", padx=(0, 8), pady=1)
            self.tracker_labels[num] = lbl

    def start_new_game(self, auto_deal=True):
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

        self.deck = random.sample(self.cartas, len(self.cartas))
        self.current_trio = []
        self.revealed_flags = [False, False, False]
        self.animating_slots = [False, False, False]
        self._anim_frames.clear()
        self.reveal_index = 0
        self.is_paused = False
        self.is_dealing = False
        self.pause_btn.config(image=self.ui_images["pause"])

        for i in range(3):
            self.card_slots[i].config(image=self.card_back_img)
            self.card_labels[i].config(text="")

        for num, lbl in self.tracker_labels.items():
            lbl.config(text=f"{num}.", font=TRACKER_ITEM_FONT, fg="#111111")

        self.status_label.config(text=f"Deck shuffled! {len(self.deck)} cards remaining.")
        if auto_deal:
            self.deal_next_three()

    def deal_next_three(self):
        if self.is_paused or self.is_dealing:
            return

        if not self.deck:
            self.status_label.config(text="¡Lotería! All 54 cards have been called.")
            return

        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

        self.is_dealing = True
        self.revealed_flags = [False, False, False]
        self.animating_slots = [False, False, False]
        self._anim_frames.clear()

        for i in range(3):
            self.card_slots[i].config(image=self.card_back_img)
            self.card_labels[i].config(text="")

        count = min(3, len(self.deck))
        self.current_trio = [self.deck.pop(0) for _ in range(count)]
        self.reveal_index = 0
        self.schedule_next_auto_reveal()

    def schedule_next_auto_reveal(self):
        if self.is_paused:
            return

        while self.reveal_index < len(self.current_trio) and self.revealed_flags[self.reveal_index]:
            self.reveal_index += 1

        if self.reveal_index < len(self.current_trio):
            self.after_id = self.root.after(
                REVEAL_DELAY_MS, lambda: self.reveal_card_slot(self.reveal_index, from_timer=True)
            )
        else:
            self.finish_trio_if_ready()

    def on_card_click(self, slot_idx):
        """Reveals a face-down card immediately when clicked."""
        if self.is_paused:
            return
        if slot_idx >= len(self.current_trio):
            return
        if self.revealed_flags[slot_idx] or self.animating_slots[slot_idx]:
            return

        self.reveal_card_slot(slot_idx, from_timer=False)

    def reveal_card_slot(self, slot_idx, from_timer=False):
        if slot_idx >= len(self.current_trio) or self.revealed_flags[slot_idx]:
            return

        self.revealed_flags[slot_idx] = True
        self.animating_slots[slot_idx] = True

        carta_str = self.current_trio[slot_idx]
        num_str, name = carta_str.split(" ", 1)
        card_num = int(num_str)
        target_pil = self.card_pils[card_num]

        self.tracker_labels[card_num].config(
            text=f"{card_num}. {name}",
            font=TRACKER_ITEM_ACTIVE_FONT,
            fg="#8B0000",
        )

        self._animate_flip(slot_idx, carta_str, target_pil, step=0)

        if from_timer:
            self.reveal_index = max(self.reveal_index + 1, slot_idx + 1)
            self.schedule_next_auto_reveal()
        else:
            self.finish_trio_if_ready()

    def _animate_flip(self, slot_idx, carta_str, target_pil, step):
        """Simulates a horizontal card flip by squeezing width then expanding card face."""
        total_steps = FLIP_STEPS * 2
        if step <= total_steps:
            if step < FLIP_STEPS:
                ratio = max(0.06, 1.0 - (step / FLIP_STEPS))
                source_pil = self.card_back_pil
            elif step == FLIP_STEPS:
                self.card_labels[slot_idx].config(text=carta_str)
                ratio = 0.06
                source_pil = target_pil
            else:
                ratio = min(1.0, (step - FLIP_STEPS) / FLIP_STEPS)
                source_pil = target_pil

            new_w = max(8, int(CARD_W * ratio))
            scaled = source_pil.resize((new_w, CARD_H), Image.Resampling.LANCZOS)

            canvas = Image.new("RGB", (CARD_W, CARD_H), BG_COLOR)
            offset_x = (CARD_W - new_w) // 2
            canvas.paste(scaled, (offset_x, 0))

            tk_frame = ImageTk.PhotoImage(canvas)
            self._anim_frames[slot_idx] = tk_frame
            self.card_slots[slot_idx].config(image=tk_frame)

            self.root.after(
                FLIP_FRAME_MS,
                lambda: self._animate_flip(slot_idx, carta_str, target_pil, step + 1),
            )
        else:
            self._anim_frames.pop(slot_idx, None)
            self.card_slots[slot_idx].config(image=self.card_images[int(carta_str.split(" ", 1)[0])])
            self.card_labels[slot_idx].config(text=carta_str)
            self.animating_slots[slot_idx] = False
            self.finish_trio_if_ready()

    def finish_trio_if_ready(self):
        if self.current_trio and all(self.revealed_flags) and not any(self.animating_slots):
            if self.after_id:
                self.root.after_cancel(self.after_id)
                self.after_id = None
            self.is_dealing = False
            if self.deck:
                self.status_label.config(
                    text=f"Cards remaining: {len(self.deck)} — Click SHUFFLE for the next 3."
                )
            else:
                self.status_label.config(text="¡Lotería! All 54 cards have been called.")

    def toggle_pause(self):
        self.is_paused = not self.is_paused

        if self.is_paused:
            self.pause_btn.config(image=self.ui_images["play"])
            self.status_label.config(text="PAUSED (¡Buenas!) — Press Play to resume.")
            if self.after_id:
                self.root.after_cancel(self.after_id)
                self.after_id = None
        else:
            self.pause_btn.config(image=self.ui_images["pause"])
            if self.current_trio and not all(self.revealed_flags):
                self.is_dealing = True
                self.status_label.config(text="Resumed — click a card or wait for auto-reveal.")
                self.schedule_next_auto_reveal()
            else:
                self.is_dealing = False
                if self.deck:
                    self.status_label.config(text=f"Resumed — {len(self.deck)} cards remaining.")
                else:
                    self.status_label.config(text="¡Lotería! All 54 cards have been called.")

    def confirm_reset(self):
        was_paused = self.is_paused
        if not was_paused:
            self.toggle_pause()

        answer = messagebox.askyesno(
            "Reset Game",
            "Are you sure you want to reset the game?",
            icon="warning",
        )
        if answer:
            self.start_new_game(auto_deal=True)
        elif not was_paused:
            self.toggle_pause()


if __name__ == "__main__":
    root = tk.Tk()
    app = LoteriaApp(root)
    root.mainloop()
