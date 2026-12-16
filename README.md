# Lotería Mexicana — Host Control Board

A desktop GUI application built with Python, Tkinter, and Pillow for hosting traditional Mexican Lotería games. Designed with a classic Don Clemente-inspired aesthetic, it manages the deck, displays cards in sets of three with interactive flip animations, and tracks all 54 called cards on a live board.

---

## Features

* **3-Card Center Stage:** Deals 3 shuffled cards at a time face-down.
* **Click-to-Reveal & Auto-Flip:** Click any face-down card to flip and reveal it immediately with a smooth horizontal card-flip animation, or wait 4 seconds for the next card to auto-flip.
* **Host Controls:**
  * **SHUFFLE:** Deals the next set of 3 cards from the remaining deck.
  * **PAUSE / PLAY (`❚❚` / `▶`):** Instantly pauses the auto-flip timer when a player calls *"¡Buenas!"* and resumes right where the round left off.
  * **RESET:** Prompts a **Yes / No** confirmation dialog before clearing the board and reshuffling all 54 cards.
* **Live `Cartas` Tracker (`1–54`):** Automatically logs each revealed card under its corresponding number on the right-hand board so the host can verify winning *tablas*.
* **Portable Paths:** Uses relative paths anchored to the script's directory, allowing the project to run directly from a USB drive across different computers.

---

## Project Structure

Ensure your project directory is organized as follows:

```text
Loteria game/
├── loteria_gui.py          # Main Tkinter desktop application
├── cartas.txt              # List of all 54 card numbers and names (1 per line)
├── README.md               # Project documentation
├── card_deck/              # Card artwork (rounded automatically at runtime)
│   ├── card_back.jpg
│   ├── 01_el_gallo.jpg
│   ├── 02_el_diablito.jpg
│   ├── ...
│   └── 54_la_rana.jpg
└── loteria_ui_assets/      # Custom banner and button graphics
    ├── banner_loteria.png
    ├── btn_pause.png
    ├── btn_play.png
    ├── btn_reset.png
    └── btn_shuffle.png
```

---

## Prerequisites & Installation

1. **Python 3.8+** (with `tkinter` included—standard with official Windows/macOS Python installers).
2. **Pillow** (for image resizing, rounded card corners, and flip animation frames).

Install Pillow from your terminal (or VS Code integrated terminal):

```bash
python -m pip install pillow
```

---

## How to Run

1. Open a terminal inside the `Loteria game` folder (or open the folder in **VS Code**).
2. Launch the application:

```bash
python loteria_gui.py
```

### Optional: Auto-Reload During Development
If you are customizing layouts, colors, or timings and want the window to restart automatically whenever you save a file:

```bash
python -m pip install watchfiles
python -m watchfiles "python loteria_gui.py" .
```

---

## Customization

You can adjust key settings at the top of `loteria_gui.py`:

* `REVEAL_DELAY_MS = 4000` — Time (in milliseconds) before an unclicked card automatically flips.
* `CARD_W, CARD_H = 200, 300` — Dimensions of each card displayed in the center stage.
* `CORNER_RADIUS = 18` — Corner roundness applied to card images.
* `BG_COLOR = "#FDE98D"` — Main board background color.

---

## Credits & License

* Card flip interaction adapted from [Uiverse.io by Javierrocadev](https://uiverse.io/Javierrocadev/funny-cobra-5) (MIT License, Copyright (c) Javierrocadev / Javier Roca).
* Traditional Lotería deck artwork based on the classic *Don Clemente Gallo* (est. 1887) edition.