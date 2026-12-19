from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import Any, Callable

from gui.theme import (
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_HEADER,
    FONT_SMALL,
    MC_PALETTE,
    CraftingProgressBar,
    PixelButton,
    PixelPanel,
    SpriteCache,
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
        self.leaf_image_path: str | None = None
        self._crop_canvases: dict[str, tk.Canvas] = {}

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

        PixelButton(footer, text="RUN FORWARD CHAINING", command=self._submit, width=235, height=46, fg=MC_PALETTE["text"]).pack(side="left", padx=(0, 10))
        PixelButton(footer, text="RESET FIELD FACTS", command=self._clear_all, width=225, height=46, fg=MC_PALETTE["text"]).pack(side="left", padx=6)
        PixelButton(footer, text="EXPORT REPORT", command=self._export_clicked, width=205, height=46, fg=MC_PALETTE["text"]).pack(side="left", padx=6)
        PixelButton(footer, text="RULE MANAGER", command=self._admin_clicked, width=205, height=46, fg=MC_PALETTE["text"]).pack(side="right")

    def _build_observations(self, parent: tk.Widget) -> None:
        tk.Label(parent, text="Crop Selection", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_HEADER).pack(anchor="w")

        grid = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        grid.pack(anchor="w", pady=(6, 12))
        for idx, (atom_name, label, accent) in enumerate(CROP_SLOTS):
            slot = tk.Canvas(grid, width=64, height=64, bg=MC_PALETTE["stone_mid"], highlightthickness=0, cursor="hand2")
            slot.grid(row=idx // 3, column=idx % 3, padx=4, pady=4)
            draw_stone_bevel(slot, 0, 0, 64, 64, fill=MC_PALETTE["slot_bg"], border=3, sunken=True)
            slot.create_oval(16, 14, 48, 46, fill=accent, outline="#1C1917", width=2)
            slot.create_text(32, 55, text=label[:6], fill=MC_PALETTE["text"], font=("Courier New", 7, "bold"))
            slot.bind("<Button-1>", lambda _e, c=atom_name: self._select_crop(c))
            self._crop_canvases[atom_name] = slot

        tk.Label(parent, text="Symptoms", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_HEADER).pack(anchor="w")
        self.sym_frame = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        self.sym_frame.pack(fill="x", pady=(4, 12))

        tk.Label(parent, text="Environment", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_HEADER).pack(anchor="w")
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
                font=FONT_BODY,
                anchor="w",
            ).pack(fill="x", pady=2)

        img_row = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        img_row.pack(fill="x", pady=(10, 0))
        self.img_label = tk.Label(
            img_row,
            text="[No leaf PNG]",
            bg=MC_PALETTE["slot_bg"],
            fg=MC_PALETTE["muted"],
            font=FONT_SMALL,
            anchor="w",
            padx=6,
            pady=4,
        )
        self.img_label.pack(side="left", fill="x", expand=True, padx=(0, 6))
        PixelButton(img_row, text="LEAF IMG", command=self._pick_image, width=82, height=30, fg=MC_PALETTE["green"]).pack(side="right")

    def _build_crafting_chain(self, parent: tk.Widget) -> None:
        tk.Label(
            parent,
            text="Active Fact Database",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
        ).pack(anchor="w")

        tk.Label(
            parent,
            text="Rule Firing",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_HEADER,
        ).pack(pady=(6, 4))

        self.firing_bar = CraftingProgressBar(parent, height=26)
        self.firing_bar.pack(fill="x", pady=(0, 12))
        self.firing_bar.set_progress(0.25, "READY")

        self.chain_box = tk.Text(
            parent,
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY_BOLD,
            relief="sunken",
            bd=4,
            wrap="word",
            state="disabled",
            padx=12,
            pady=12,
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
        draw_stone_bevel(self.icon_canvas, 0, 0, 84, 84, fill=MC_PALETTE["slot_bg"], border=3, sunken=True)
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

        tk.Label(parent, text="Symptom Match: --", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_SMALL).pack(anchor="w")
        self.match_bar = CraftingProgressBar(parent, height=18)
        self.match_bar.pack(fill="x", pady=(2, 8))

        self.conf_lbl = tk.Label(parent, text="Confidence: --", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_BODY_BOLD)
        self.conf_lbl.pack(anchor="w", pady=(0, 8))

        tk.Label(parent, text="Recommended Actions", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.actions_lbl = tk.Label(
            parent,
            text="- Select crop & symptoms\n- Run forward chaining",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY,
            justify="left",
            anchor="w",
        )
        self.actions_lbl.pack(fill="x", pady=(2, 10))

        tk.Label(parent, text="Sources Cited", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["gold"], font=FONT_BODY_BOLD).pack(anchor="w")
        self.sources_lbl = tk.Label(
            parent,
            text="- Pending KB run",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["muted"],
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
                slot.create_rectangle(2, 2, 62, 62, outline=MC_PALETTE["gold"], width=3, tags="ring")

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
                font=FONT_BODY,
                anchor="w",
            ).pack(fill="x", pady=1)

    def _pick_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Select PlantVillage Leaf Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp"), ("All files", "*.*")],
        )
        if path:
            self.leaf_image_path = path
            self.img_label.config(text=Path(path).name, fg=MC_PALETTE["gold"])

    def _clear_all(self) -> None:
        for v in self.symptom_vars.values():
            v.set(False)
        for v in self.env_vars.values():
            v.set(False)
        self.leaf_image_path = None
        self.img_label.config(text="[No leaf PNG]", fg=MC_PALETTE["muted"])
        self.firing_bar.set_progress(0.0, "CLEARED")
        if self.on_clear:
            self.on_clear()

    def _export_clicked(self) -> None:
        if self.on_export_quick:
            self.on_export_quick()

    def _admin_clicked(self) -> None:
        if self.on_open_admin:
            self.on_open_admin()

    def set_busy(self, busy: bool, message: str = "CNN is analysing the leaf...") -> None:
        if busy:
            self.firing_bar.set_progress(0.55, "CNN...", MC_PALETTE["gold"])
            self.set_status(message, MC_PALETTE["gold"])
        else:
            self.firing_bar.set_progress(0.75, "CHAINING...", MC_PALETTE["gold"])

    def set_status(self, text: str, color: str = MC_PALETTE["muted"]) -> None:
        self.sources_lbl.config(text=text, fg=color)

    def _set_chain_text(self, text: str) -> None:
        self.chain_box.configure(state="normal")
        self.chain_box.delete("1.0", "end")
        self.chain_box.insert("1.0", text)
        self.chain_box.configure(state="disabled")

    def sync_diagnosis_card(self, payload: dict[str, Any]) -> None:
        title = payload.get("diagnosis_title") or "Rule Inference Complete"
        prio = payload.get("priority", 30)
        match_ratio = float(payload.get("symptom_match", 0.75))
        conf_ratio = float(payload.get("confidence", match_ratio))
        actions = payload.get("actions") or ["Inspect proof chain in Inference Rules tab."]
        sources = payload.get("sources") or ["KB-SQLITE"]

        self.diag_title.config(text=title)
        self.priority_badge.config(text=f"Priority: {prio}")
        self.match_bar.set_progress(match_ratio, f"{match_ratio * 100:.0f}%")
        self.conf_lbl.config(text=f"Confidence: {conf_ratio * 100:.0f}%")
        self.actions_lbl.config(text="\n".join(f"- {a}" for a in actions[:4]))
        self.sources_lbl.config(text="- Source: " + ", ".join(sources[:4]))
        self.firing_bar.set_progress(1.0, "FIRED", MC_PALETTE["green"])
        self._set_chain_text(payload.get("proof_text") or "")

    def _submit(self) -> None:
        facts = [self.selected_crop.get()]
        facts.extend(k for k, v in self.symptom_vars.items() if v.get())
        facts.extend(k for k, v in self.env_vars.items() if v.get())
        self.firing_bar.set_progress(0.75, "CHAINING...")
        self.on_submit(
            {
                "crop": self.selected_crop.get(),
                "input_facts": facts,
                "leaf_image_path": self.leaf_image_path,
            }
        )