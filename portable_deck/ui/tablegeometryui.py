"""Draw the shared table at card scale when geometry is in use."""
import tkinter as tk

from ..core.tablegeometry import card_bounds, part_bounds, subtract


class GeometryBoard:
    def __init__(self, table, parent, view):
        scale = table.zoom_percent / 100
        ordered = sorted(view.cards, key=lambda card: (card.layer, card.index))
        cards = [(card, card_bounds(card.position, card.rotation, card.offset)) for card in ordered]
        left = min(box[0] for _, box in cards) - 6
        top = min(box[1] for _, box in cards) - 6
        width = max(box[2] for _, box in cards) - left + 6
        height = max(box[3] for _, box in cards) - top + 6
        self.canvas = tk.Canvas(parent, width=round(width * scale), height=round(height * scale),
                                highlightthickness=0)
        self.canvas.pack(anchor="w")
        self.table = table
        self.scale = scale
        self.origin = left, top
        for card, box in cards:
            self.draw_card(card, box)
        slots = tk.Frame(parent)
        slots.pack(anchor="w")
        for index, (row, column) in enumerate(view.available_positions):
            position = row, column
            button = tk.Button(slots, text=f"Empty ({row + 1}, {column + 1})",
                               command=lambda spot=position: table.select_slot(spot))
            button._table_drop_position = position
            if position == table.selected_position:
                button.configure(bg="lightgreen")
            button.grid(row=index // 4, column=index % 4, sticky="ew")

    def point(self, x, y):
        left, top = self.origin
        return (x - left) * self.scale, (y - top) * self.scale

    def draw_card(self, card, box):
        x1, y1, x2, y2 = box
        tag = f"card_{card.index}"
        fill = "#fffdf1" if card.face_up else "#cedaed"
        outline = "#2977ac" if card.index == self.table.selected_index else "#42484f"
        self.canvas.create_rectangle(*self.point(x1, y1), *self.point(x2, y2),
                                     fill=fill, outline=outline, width=2, tags=tag)
        self.draw_label(*self.point(x1, y1), *self.point(x2, y2),
                        f"#{card.index + 1} {card.card if card.face_up else 'Face down'}", tag, card.rotation)
        for name, part in card.parts:
            self.draw_part(card, box, tag, name, part)
        if card.active_region:
            active = part_bounds(box, card.rotation, card.active_region)
            for left, top, right, bottom in subtract(box, active):
                self.canvas.create_rectangle(*self.point(left, top), *self.point(right, bottom),
                                             fill="#414b54", stipple="gray50", width=0,
                                             tags=(tag, "inactive_region"))
        self.canvas.tag_bind(tag, "<Button-1>", lambda event: self.table.select_card(card.index))
        self.canvas.tag_bind(tag, "<Button-3>", lambda event: self.table.open_card_menu(event, card.index))


    def draw_part(self, card, box, tag, name, part):
        left, top, right, bottom = part_bounds(box, card.rotation, part)
        x1, y1 = self.point(left, top)
        x2, y2 = self.point(right, bottom)
        self.canvas.create_rectangle(x1, y1, x2, y2, fill="#e1ead5", outline="#58654f", tags=tag)
        self.draw_label(x1, y1, x2, y2, name, tag, card.rotation)

    def draw_label(self, x1, y1, x2, y2, text, tag, angle=0):
        font = self.table.card_font
        width, height = x2 - x1, y2 - y1
        if angle % 180:
            width, height = height, width
        if height < font.metrics("linespace") + 2:
            return
        while text and font.measure(text) > width - 4:
            text = text[:-1]
        if text:
            self.canvas.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text,
                                    angle=-angle, font=font, tags=tag)
