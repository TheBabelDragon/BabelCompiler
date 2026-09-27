# -*- coding: utf-8 -*-
"""
Pythonista UI front-end for the Ultimate Angelic Cipher.

This module depends on Pythonista's `ui` and `clipboard` modules.
All computation is delegated to the pure reference implementation
in `reference.angelic_cipher`.
"""

import sys
from pathlib import Path

# Allow running from the repo root or from the apps/ directory
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import ui
import clipboard

from reference.angelic_cipher import BiblicalAngelicCipher, get_default_cipher


def encode_action(sender, input_tv, output_tv, cipher: BiblicalAngelicCipher):
    text = input_tv.text or ""
    heb_text = cipher.transliterate_english_to_hebrew(text)
    encoded = cipher.encode(heb_text)
    table_lines = []

    table_lines.append(f"{'TRANSLIT':<25} | {'SUM':>5} | {'HEBREW':^6}")
    table_lines.append("-" * 55)

    for val, pair, translit in encoded:
        if pair[0]:
            translit_str = f"{','.join(translit[0])} + {','.join(translit[1])}"
            sum_col = f"{val:>5}"
            heb_col = f"{pair[0]}{pair[1]}".center(6)
        else:
            translit_str = "■"
            sum_col = " " * 5
            heb_col = "■".center(6)
        table_lines.append(f"{translit_str:<25} | {sum_col} | {heb_col}")

    decoded = cipher.decode(encoded)
    checksum = cipher.checksum(heb_text)

    visual_break = "\n⸻⸻⸻ End of Output ⸻⸻⸻\n"

    output_tv.text = (
        "\n".join(table_lines)
        + visual_break
        + f"Decoded Hebrew: {decoded}\nChecksum: {checksum}\n"
    )

    # Scroll to top automatically
    output_tv.scroll_range_to_visible((0, 0, 1, 1))


def clear_action(input_tv, output_tv):
    input_tv.text = ""
    output_tv.text = ""


def create_ui():
    cipher = get_default_cipher()
    v = ui.View()
    v.name = "Ultimate Angelic Cipher"
    v.background_color = "#f9f9f9"
    v.flex = "WH"

    # Input
    input_label = ui.Label(
        frame=(20, 20, 360, 20),
        text="Paste text (Hebrew or English):",
        font=("Arial", 14),
    )
    v.add_subview(input_label)
    input_tv = ui.TextView(frame=(20, 50, 360, 100), font=("Arial", 14), editable=True)
    input_tv.border_width = 1
    input_tv.border_color = "#ccc"
    input_tv.corner_radius = 8
    input_tv.background_color = "#ffffff"
    input_tv.flex = "W"
    v.add_subview(input_tv)

    # Output
    output_label = ui.Label(frame=(20, 160, 360, 20), text="Results:", font=("Arial", 14))
    v.add_subview(output_label)
    output_tv = ui.TextView(frame=(20, 190, 360, 400), font=("Courier", 12), editable=False)
    output_tv.border_width = 1
    output_tv.border_color = "#ccc"
    output_tv.corner_radius = 8
    output_tv.background_color = "#ffffff"
    output_tv.flex = "WH"
    output_tv.scroll_enabled = True
    output_tv.always_bounces_vertical = True
    v.add_subview(output_tv)

    # Buttons
    button_width = 110
    button_height = 50
    spacing = 20
    x_start = 20
    y_buttons = 600

    encode_button = ui.Button(
        frame=(x_start, y_buttons, button_width, button_height),
        title="Encode & Decode",
        background_color="#4CAF50",
        tint_color="white",
        corner_radius=10,
    )
    encode_button.action = lambda sender: encode_action(sender, input_tv, output_tv, cipher)
    v.add_subview(encode_button)

    clear_button = ui.Button(
        frame=(x_start + button_width + spacing, y_buttons, button_width, button_height),
        title="Clear",
        background_color="#f44336",
        tint_color="white",
        corner_radius=10,
    )
    clear_button.action = lambda sender: clear_action(input_tv, output_tv)
    v.add_subview(clear_button)

    copy_button = ui.Button(
        frame=(x_start + 2 * (button_width + spacing), y_buttons, button_width, button_height),
        title="Copy Output",
        background_color="#2196F3",
        tint_color="white",
        corner_radius=10,
    )
    copy_button.action = lambda sender: clipboard.set(output_tv.text)
    v.add_subview(copy_button)

    return v


if __name__ == "__main__":
    ui_view = create_ui()
    ui_view.present("sheet")
