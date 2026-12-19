from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from gui.theme import (
    SOFT_FONT_FAMILY,
    FONT_BODY_BOLD,
    FONT_HEADER,
    FONT_SMALL,
    MC_PALETTE,
    CraftingProgressBar,
    PixelButton,
    PixelPanel,
    SpriteCache,
    draw_rounded_rect,
    draw_stone_bevel,
)

CROP_SLOTS: list[tuple[str, str, str]] = [
    ("Crop_Orange", "Orange", "#F97316"),
    ("Crop_Mango", "Mango", "#EAB308"),
    ("Crop_Grapes", "Grapes", "#9333EA"),
    ("Crop_Tomato", "Tomato", "#EF4444"),
    ("Crop_Potato", "Potato", "#D6A86C"),
    ("Crop_Pepper", "Pepper", "#DC2626"),
]

CROP_PIXEL_SPRITES: dict[str, tuple[list[str], dict[str, str]]] = {
    "Crop_Orange": (
        [
            "....L...",
            "...GLL..",
            "..OOOO..",
            ".OOBBOO.",
            ".OOOOOO.",
            ".OODOOO.",
            "..OOOO..",
            "...DD...",
        ],
        {"G": "#22C55E", "L": "#86EFAC", "O": "#F97316", "B": "#FDBA74", "D": "#C2410C"},
    ),
    "Crop_Mango": (
        [
            "....GG..",
            "...GYR..",
            "..YYRR..",
            ".YYYRRR.",
            ".YYYRRR.",
            "..YYRR..",
            "...DR...",
            "....D...",
        ],
        {"G": "#16A34A", "Y": "#FACC15", "R": "#EF4444", "D": "#B91C1C"},
    ),
    "Crop_Grapes": (
        [
            "...GG...",
            "..PP.P..",
            ".PPPPPP.",
            ".PMPPPP.",
            ".PPPPPP.",
            "..PPPP..",
            "...DP...",
            "....D...",
        ],
        {"G": "#4ADE80", "P": "#9333EA", "M": "#C084FC", "D": "#581C87"},
    ),
    "Crop_Tomato": (
        [
            "...GG...",
            "..GGGG..",
            ".RRRRRR.",
            ".RWRRRR.",
            ".RRRRRR.",
            ".RRRRRR.",
            "..RRRR..",
            "...DD...",
        ],
        {"G": "#16A34A", "R": "#EF4444", "W": "#FCA5A5", "D": "#991B1B"},
    ),
    "Crop_Potato": (
        [
            "........",
            "..TTTT..",
            ".TBTBTT.",
            ".TTTTTT.",
            ".TTDTTT.",
            "..TTTT..",
            "...DD...",
            "........",
        ],
        {"T": "#D6A86C", "B": "#E7C596", "D": "#854D0E"},
    ),
    "Crop_Pepper": (
        [
            "...GG...",
            "..GRRG..",
            ".RRRRRR.",
            ".RWRRRR.",
            ".RRRRRR.",
            "..RRRR..",
            "..R..R..",
            "..D..D..",
        ],
        {"G": "#15803D", "R": "#DC2626", "W": "#FCA5A5", "D": "#7F1D1D"},
    ),
}

SYMPTOMS_BY_CROP: dict[str, list[tuple[str, str]]] = {
    "Crop_Orange": [
        ("Sym_BlotchyMottle", "Blotchy mottle"),
        ("Sym_YellowShoots", "Yellow shoots"),
        ("Sym_YellowVeins", "Yellow veins"),
        ("Sym_GreenIslands", "Green islands"),
        ("Sym_RaisedCorkyLesions", "Raised corky lesions"),
        ("Sym_YellowHalo", "Yellow halo"),
    ],
    "Crop_Mango": [
        ("Sym_SunkenBlackFruitLesions", "Sunken black lesions"),
        ("Sym_TearStains", "Tear stains"),
        ("Sym_BlackPanicleSpots", "Panicle spots"),
        ("Sym_FlowerDeath", "Flower death"),
        ("Sym_PowderOnFlush", "Powder on flush"),
        ("Sym_BlackRaisedAngularSpots", "Angular spots"),
    ],
    "Crop_Grapes": [
        ("Sym_YellowOilSpots", "Yellow oil spots"),
        ("Sym_WhiteDownyUnderside", "Downy underside"),
        ("Sym_WhitePowderSurfaces", "White powder"),
        ("Sym_TanCircularSpots", "Tan circular spots"),
        ("Sym_ReddishBrownBorder", "Reddish border"),
        ("Sym_BlackDotsCenter", "Black dots"),
    ],
    "Crop_Tomato": [
        ("Sym_ConcentricRings", "Concentric rings"),
        ("Sym_YellowHalo", "Leaf spots"),
        ("Sym_TwigDieback", "Wilt"),
        ("Sym_DarkStemLesions", "Stem lesions"),
    ],
    "Crop_Potato": [
        ("Sym_ConcentricRings", "Target spots"),
        ("Sym_YellowHalo", "Yellow halo"),
    ],
    "Crop_Pepper": [
        ("Sym_RaisedCorkyLesions", "Corky lesions"),
        ("Sym_YellowHalo", "Yellow halo"),
    ],
}

ENV_FACTS: list[tuple[str, str]] = [
    ("Wx_RainRecent", "High Humidity / Rain"),
    ("Wx_LeafWetnessLong", "Warm / Wet Canopy"),
    ("Field_AsianCitrusPsyllidPresent", "Vector / Soil Risk"),
]

MAX_VISIBLE_ROOT_LINES = 8


class DiagnoseView(tk.Frame):
    def __init__(
        self,
        parent: tk.Widget,
        on_submit: Callable[[dict[str, Any]], None],
        on_clear: Callable[[], None] | None = None,
        on_open_admin: Callable[[], None] | None = None,
        on_export_quick: Callable[[], None] | None = None,
        sprites: SpriteCache | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_submit = on_submit
        self.on_clear = on_clear
        self.on_open_admin = on_open_admin
        self.on_export_quick = on_export_quick
        self.sprites = sprites or SpriteCache()

        self.selected_crop = tk.StringVar(value="Crop_Orange")
        self.symptom_vars: dict[str, tk.BooleanVar] = {}
        self.env_vars: dict[str, tk.BooleanVar] = {}
        self._crop_canvases: dict[str, tk.Canvas] = {}
        self.footer_tab_buttons: dict[str, PixelButton] = {}
        self._stream_job: str | None = None
        self._stream_lines: list[str] = []
        self._visible_root_lines: list[str] = []
        self._stream_idx = 0
        self._stream_done_cb: Callable[[], None] | None = None

        self._build_layout()
        self._rebuild_symptoms()
        self._highlight_crop_slots()

    def _build_layout(self) -> None:
        cols = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=3, minsize=270)
        cols.columnconfigure(1, weight=5, minsize=400)
        cols.columnconfigure(2, weight=3, minsize=290)
        cols.rowconfigure(0, weight=1)

        left = PixelPanel(cols, title="Field Observations", fill=MC_PALETTE["stone_mid"], pad=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._build_observations(left.inner)

        center = PixelPanel(
            cols,
            title="Inference Engine - Crafting Proof Chain",
            fill=MC_PALETTE["stone_mid"],
            pad=12,
        )
        center.grid(row=0, column=1, sticky="nsew", padx=4)
        self._build_crafting_chain(center.inner)

        right = PixelPanel(
            cols,
            title="Diagnosis & Field Remedy",
            fill=MC_PALETTE["stone_mid"],
            pad=12,
        )
        right.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        self._build_remedy_card(right.inner)

        footer = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        footer.pack(fill="x", pady=(10, 0))
        tk.Frame(footer, bg=MC_PALETTE["stone_rim"], height=2).pack(fill="x", pady=(0, 2))

        footer_tabs = tk.Frame(footer, bg=MC_PALETTE["stone_mid"])
        footer_tabs.pack(fill="x")

        def _select_footer_tab(key: str, action: Callable[[], None]) -> None:
            for k, b in self.footer_tab_buttons.items():
                b.set_selected(k == key)
            action()

        left_footer_tabs = [
            ("run", "RUN FORWARD CHAINING", 235, self._submit),
            ("clear", "RESET FIELD FACTS", 225, self._clear_all),
            ("export", "EXPORT REPORT", 205, self._export_clicked),
        ]
        for key, label, w, cb in left_footer_tabs:
            btn = PixelButton(
                footer_tabs,
                text=label,
                command=lambda k=key, fn=cb: _select_footer_tab(k, fn),
                width=w,
                height=46,
                fg=MC_PALETTE["text"],
                tab_mode=True,
            )
            btn.pack(side="left", padx=(0, 4))
            self.footer_tab_buttons[key] = btn

        admin_tab = PixelButton(
            footer_tabs,
            text="RULE MANAGER",
            command=lambda: _select_footer_tab("admin", self._admin_clicked),
            width=205,
            height=46,
            fg=MC_PALETTE["text"],
            tab_mode=True,
        )
        admin_tab.pack(side="right")
        self.footer_tab_buttons["admin"] = admin_tab

    @staticmethod
    def _draw_pixel_crop(canvas: tk.Canvas, crop_atom: str, fallback_color: str) -> None:
        grid_rows, palette = CROP_PIXEL_SPRITES.get(crop_atom, ([], {}))
        if not grid_rows:
            canvas.create_oval(16, 14, 48, 46, fill=fallback_color, outline="#1C1917", width=2)
            return

        ox, oy = 14, 8
        px = 4
        for r_idx, row in enumerate(grid_rows):
            for c_idx, ch in enumerate(row):
                if ch == ".":
                    continue
                color = palette.get(ch, fallback_color)
                x1 = ox + c_idx * px
                y1 = oy + r_idx * px
                canvas.create_rectangle(x1, y1, x1 + px, y1 + px, fill=color, outline="")

    def _build_observations(self, parent: tk.Widget) -> None:
        tk.Label(parent, text="Crop Selection", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_HEADER).pack(anchor="w")

        grid = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        grid.pack(anchor="w", pady=(6, 12))
        for idx, (atom_name, label, accent) in enumerate(CROP_SLOTS):
            slot = tk.Canvas(grid, width=64, height=64, bg=MC_PALETTE["stone_mid"], highlightthickness=0, cursor="hand2")
            slot.grid(row=idx // 3, column=idx % 3, padx=4, pady=4)
            draw_stone_bevel(slot, 0, 0, 64, 64, fill=MC_PALETTE["slot_bg"], border=3, sunken=True, radius=8)
            self._draw_pixel_crop(slot, atom_name, accent)
            slot.create_text(32, 55, text=label[:6], fill=MC_PALETTE["text"], font=(SOFT_FONT_FAMILY, 8, "bold"))
            slot.bind("<Button-1>", lambda _e, c=atom_name: self._select_crop(c))
            self._crop_canvases[atom_name] = slot

        tk.Label(parent, text="Symptoms", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_HEADER).pack(anchor="w")
        self.sym_frame = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        self.sym_frame.pack(fill="x", pady=(4, 12))

        tk.Label(parent, text="Environment", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_HEADER).pack(anchor="w")
        for fact, text in ENV_FACTS:
            var = tk.BooleanVar(value=False)
            self.env_vars[fact] = var
            tk.Checkbutton(
                parent,
                text=text,
                variable=var,
                bg=MC_PALETTE["stone_mid"],
                fg=MC_PALETTE["text"],
                selectcolor=MC_PALETTE["slot_bg"],
                activebackground=MC_PALETTE["stone_mid"],
                activeforeground=MC_PALETTE["gold"],
                font=FONT_BODY_BOLD,
                anchor="w",
            ).pack(fill="x", pady=2)

    def _build_crafting_chain(self, parent: tk.Widget) -> None:
        tk.Label(
            parent,
            text="Active Fact Database",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["gold"],
            font=FONT_HEADER,
        ).pack(anchor="w")

        tk.Label(
            parent,
            text="Rule Firing",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(pady=(6, 4))

        self.firing_bar = CraftingProgressBar(parent, height=26)
        self.firing_bar.pack(fill="x", pady=(0, 12))
        self.firing_bar.set_progress(0.25, "READY")

        self.chain_box = tk.Text(
            parent,
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
            relief="flat",
            bd=4,
            wrap="word",
            state="disabled",
            padx=12,
            pady=12,
            highlightthickness=1,
            highlightbackground="#787B82",
        )
        self.chain_box.pack(fill="both", expand=True)
        self._set_chain_text(
            "[Crop_Orange] + [Sym_BlotchyMottle]\n"
            "          |\n"
            "          v\n"
            "  -> [Sus_Orange_Huanglongbing]\n"
            "   (Rule O-HLB-01, Priority: 30)\n"
            "          |\n"
            "          v\n"
            "[Select symptoms & run forward chaining]"
        )

    def _build_remedy_card(self, parent: tk.Widget) -> None:
        top = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        top.pack(fill="x", pady=(0, 10))

        self.icon_canvas = tk.Canvas(top, width=84, height=84, bg=MC_PALETTE["stone_mid"], highlightthickness=0)
        self.icon_canvas.pack(side="left", padx=(0, 10))
        draw_stone_bevel(self.icon_canvas, 0, 0, 84, 84, fill=MC_PALETTE["slot_bg"], border=3, sunken=True, radius=10)
        self.icon_canvas.create_oval(20, 18, 64, 62, fill=MC_PALETTE["green_dark"], outline=MC_PALETTE["green"], width=2)

        info = tk.Frame(top, bg=MC_PALETTE["stone_mid"])
        info.pack(side="left", fill="both", expand=True)
        tk.Label(info, text="DIAGNOSIS:", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_SMALL).pack(anchor="w")
        self.diag_title = tk.Label(
            info,
            text="Awaiting Run",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_HEADER,
            wraplength=175,
            justify="left",
        )
        self.diag_title.pack(anchor="w")
        self.priority_badge = tk.Label(
            info,
            text="Priority: --",
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["gold"],
            font=FONT_SMALL,
            padx=6,
            pady=2,
        )
        self.priority_badge.pack(anchor="w", pady=(6, 0))

        # Distinct rounded container wrapping Symptom Match, bar, and Confidence.
        metrics_card = tk.Canvas(parent, height=96, bg=MC_PALETTE["stone_mid"], highlightthickness=0)
        metrics_card.pack(fill="x", pady=(0, 10))
        metrics_inner = tk.Frame(metrics_card, bg="#47494F")
        metrics_win = metrics_card.create_window(10, 8, window=metrics_inner, anchor="nw")

        def _draw_metrics_card(_e: tk.Event[tk.Misc] | None = None) -> None:
            w = max(metrics_card.winfo_width(), 120)
            h = max(metrics_card.winfo_height(), 86)
            metrics_card.delete("card_bg")
            draw_rounded_rect(
                metrics_card, 1, 1, w - 1, h - 1,
                radius=10, fill="#47494F", outline="#868A92", width=1, tags="card_bg",
            )
            metrics_card.tag_lower("card_bg")
            metrics_card.itemconfigure(metrics_win, width=max(40, w - 20))

        metrics_card.bind("<Configure>", _draw_metrics_card)
        _draw_metrics_card()

        self.match_lbl = tk.Label(metrics_inner, text="Symptom Match: --", bg="#47494F", fg=MC_PALETTE["text"], font=FONT_SMALL)
        self.match_lbl.pack(anchor="w", pady=(2, 2))
        self.match_bar = CraftingProgressBar(metrics_inner, height=18)
        self.match_bar.pack(fill="x", pady=(0, 6))
        self.match_bar.configure(bg="#47494F")

        self.conf_lbl = tk.Label(metrics_inner, text="Confidence: --", bg="#47494F", fg=MC_PALETTE["text"], font=FONT_BODY_BOLD)
        self.conf_lbl.pack(anchor="w", pady=(0, 2))

        tk.Label(parent, text="Recommended Actions", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.actions_lbl = tk.Label(
            parent,
            text="- Select crop & symptoms\n- Run forward chaining to view conclusion & remedy",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
            justify="left",
            anchor="w",
        )
        self.actions_lbl.pack(fill="x", pady=(2, 10))

        tk.Label(parent, text="Sources Cited", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.sources_lbl = tk.Label(
            parent,
            text="• Pending KB run",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_SMALL,
            justify="left",
            anchor="w",
        )
        self.sources_lbl.pack(fill="x")

    def _select_crop(self, crop_atom: str) -> None:
        self.selected_crop.set(crop_atom)
        self._highlight_crop_slots()
        self._rebuild_symptoms()

    def _highlight_crop_slots(self) -> None:
        active = self.selected_crop.get()
        for atom_name, slot in self._crop_canvases.items():
            slot.delete("ring")
            if atom_name == active:
                draw_rounded_rect(slot, 2, 2, 62, 62, radius=8, fill="", outline=MC_PALETTE["gold"], width=3, tags="ring")

    def _rebuild_symptoms(self) -> None:
        for child in self.sym_frame.winfo_children():
            child.destroy()
        self.symptom_vars.clear()

        for sym_atom, label in SYMPTOMS_BY_CROP.get(self.selected_crop.get(), []):
            var = tk.BooleanVar(value=False)
            self.symptom_vars[sym_atom] = var
            tk.Checkbutton(
                self.sym_frame,
                text=label,
                variable=var,
                bg=MC_PALETTE["stone_mid"],
                fg=MC_PALETTE["text"],
                selectcolor=MC_PALETTE["slot_bg"],
                activebackground=MC_PALETTE["stone_mid"],
                activeforeground=MC_PALETTE["gold"],
                font=FONT_BODY_BOLD,
                anchor="w",
            ).pack(fill="x", pady=1)

    def _cancel_stream(self) -> None:
        if self._stream_job is not None:
            try:
                self.after_cancel(self._stream_job)
            except tk.TclError:
                pass
            self._stream_job = None

    def _clear_all(self) -> None:
        self._cancel_stream()
        for v in self.symptom_vars.values():
            v.set(False)
        for v in self.env_vars.values():
            v.set(False)
        self.firing_bar.set_progress(0.0, "CLEARED")
        if self.on_clear:
            self.on_clear()

    def _export_clicked(self) -> None:
        if self.on_export_quick:
            self.on_export_quick()

    def _admin_clicked(self) -> None:
        if self.on_open_admin:
            self.on_open_admin()

    def set_busy(self, busy: bool, message: str = "Running inference...") -> None:
        if busy:
            self.firing_bar.set_progress(0.15, "FIRING...", MC_PALETTE["gold"])
            self.set_status(message, MC_PALETTE["gold"])
        else:
            self.firing_bar.set_progress(1.0, "FIRED", MC_PALETTE["green"])

    def set_status(self, text: str, color: str = MC_PALETTE["text"]) -> None:
        self.sources_lbl.config(text=text, fg=color)

    def _set_chain_text(self, text: str) -> None:
        self.chain_box.configure(state="normal")
        self.chain_box.delete("1.0", "end")
        self.chain_box.insert("1.0", text)
        self.chain_box.configure(state="disabled")

    @staticmethod
    def _extract_chain_lines(payload: dict[str, Any]) -> list[str]:
        lines: list[str] = []
        for item in payload.get("trace") or []:
            if isinstance(item, dict):
                step = item.get("step", "?")
                code = item.get("rule_code", "RULE")
                atom = item.get("derived_atom", "")
                msg = item.get("message", "")
                lines.append(f"[{step}] {code} -> {atom} {msg}".strip())
                lines.append("          |")
                lines.append("          v")

        if not lines:
            raw_proof = str(payload.get("proof_text") or "").strip()
            if raw_proof:
                for raw in raw_proof.splitlines():
                    cleaned = raw.strip()
                    if cleaned:
                        lines.append(cleaned)
                        lines.append("          |")
                        lines.append("          v")

        facts = payload.get("input_facts") or []
        if facts and not lines:
            lines.append("FACTS: " + ", ".join(str(f) for f in facts))
            lines.append("          |")
            lines.append("          v")

        lines.append(f"DONE -> {payload.get('diagnosis_title') or 'Inference complete'}")
        lines.append("(Open Inference Rules tab for full chain)")
        return lines

    def stream_chain_execution(
        self,
        payload: dict[str, Any],
        step_ms: int = 420,
        on_complete: Callable[[], None] | None = None,
    ) -> None:
        """Steadily fires rules in the middle column, shedding older top lines like roots."""
        self._cancel_stream()
        self._stream_lines = self._extract_chain_lines(payload)
        self._visible_root_lines = []
        self._stream_idx = 0
        self._stream_done_cb = on_complete
        self._set_chain_text("[Starting forward chaining...]")
        self.firing_bar.set_progress(0.05, "0%", MC_PALETTE["gold"])
        self._tick_stream(step_ms)

    def _tick_stream(self, step_ms: int) -> None:
        total = max(1, len(self._stream_lines))
        if self._stream_idx < len(self._stream_lines):
            line = self._stream_lines[self._stream_idx]
            self._stream_idx += 1

            self._visible_root_lines.append(line)
            if len(self._visible_root_lines) > MAX_VISIBLE_ROOT_LINES:
                self._visible_root_lines.pop(0)

            rendered = "\n".join(
                f"{'  ' * i}{entry}" if i > 0 else entry
                for i, entry in enumerate(self._visible_root_lines)
            )
            self._set_chain_text(rendered)

            ratio = min(0.96, self._stream_idx / total)
            self.firing_bar.set_progress(ratio, f"FIRING {int(ratio * 100)}%", MC_PALETTE["gold"])
            self._stream_job = self.after(step_ms, lambda: self._tick_stream(step_ms))
            return

        self._stream_job = None
        self.firing_bar.set_progress(1.0, "FIRED", MC_PALETTE["green"])
        if self._stream_done_cb:
            cb = self._stream_done_cb
            self._stream_done_cb = None
            cb()

    @staticmethod
    def _collect_fired_sources(payload: dict[str, Any]) -> list[str]:
        collected: list[str] = []
        seen: set[str] = set()

        def _add(raw: Any) -> None:
            if not raw:
                return
            parts = raw if isinstance(raw, (list, tuple, set)) else str(raw).replace(";", ",").split(",")
            for item in parts:
                code = str(item).strip()
                if code and code not in seen:
                    seen.add(code)
                    collected.append(code)

        _add(payload.get("sources"))
        for item in payload.get("trace") or []:
            if isinstance(item, dict):
                _add(item.get("source_codes") or item.get("sources") or item.get("source"))
        return collected

    def sync_diagnosis_card(self, payload: dict[str, Any]) -> None:
        title = payload.get("diagnosis_title") or "Rule Inference Complete"
        subtitle = str(payload.get("diagnosis_subtitle") or "").strip()
        prio = payload.get("priority", 30)
        match_ratio = float(payload.get("symptom_match", 0.75))
        conf_ratio = float(payload.get("confidence", match_ratio))
        raw_actions = [str(a).strip() for a in (payload.get("actions") or []) if str(a).strip()]
        filtered_actions = [a for a in raw_actions if "inference rules tab" not in a.lower()]
        if filtered_actions:
            action_lines = [f"• {a}" for a in filtered_actions[:4]]
        elif subtitle:
            action_lines = [f"• Conclusion: {title}", f"• {subtitle}"]
        else:
            action_lines = [f"• Conclusion: {title}"]

        sources = self._collect_fired_sources(payload)

        self.diag_title.config(text=title)
        self.priority_badge.config(text=f"Priority: {prio}")
        self.match_lbl.config(text=f"Symptom Match: {match_ratio * 100:.0f}%")
        self.match_bar.set_progress(match_ratio, f"{match_ratio * 100:.0f}%")
        self.conf_lbl.config(text=f"Confidence: {conf_ratio * 100:.0f}%")
        self.actions_lbl.config(text="\n".join(action_lines))
        if sources:
            self.sources_lbl.config(text="\n".join(f"• {s}" for s in sources), fg=MC_PALETTE["text"])
        else:
            self.sources_lbl.config(text="• No rule sources recorded", fg=MC_PALETTE["text"])
        if self._stream_job is None:
            self.firing_bar.set_progress(1.0, "FIRED", MC_PALETTE["green"])
            self._set_chain_text(payload.get("proof_text") or "")

    def _submit(self) -> None:
        facts = [self.selected_crop.get()]
        facts.extend(k for k, v in self.symptom_vars.items() if v.get())
        facts.extend(k for k, v in self.env_vars.items() if v.get())
        self.firing_bar.set_progress(0.10, "FIRING...", MC_PALETTE["gold"])
        self.on_submit(
            {
                "crop": self.selected_crop.get(),
                "input_facts": facts,
            }
        )