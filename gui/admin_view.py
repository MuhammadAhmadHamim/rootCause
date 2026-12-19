from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from gui.theme import (
    FONT_SMALL,
    MC_PALETTE,
    PixelButton,
    PixelPanel,
    themed_entry,
    themed_listbox,
    themed_scrollbar,
)


def normalize_status(status: Any, enabled: bool | None = None) -> str:
    """Normalize rule/KB status labels into canonical 'enabled' or 'disabled'."""
    if isinstance(status, bool):
        return "enabled" if status else "disabled"

    raw = str(status or "").strip().lower()
    if raw in {"1", "true", "on", "yes", "enabled", "enable", "active"}:
        return "enabled"
    if raw in {"0", "false", "off", "no", "disabled", "disable", "inactive"}:
        return "disabled"

    if enabled is not None:
        return "enabled" if bool(enabled) else "disabled"
    return "disabled"


def parse_atom_list(raw: Any) -> list[str]:
    """Normalize atom inputs (list/tuple/set or delimited string) into a deduplicated list."""
    if raw is None:
        return []

    if isinstance(raw, (list, tuple, set)):
        items = list(raw)
    else:
        text = str(raw).strip()
        if not text:
            return []
        for sep in ("\n", "\r", ";", "|"):
            text = text.replace(sep, ",")
        items = text.split(",")

    parsed: list[str] = []
    seen: set[str] = set()
    for item in items:
        atom = str(item).strip().strip("[]")
        if atom and atom not in seen:
            seen.add(atom)
            parsed.append(atom)
    return parsed


class AdminView(tk.Frame):
    """Rule Manager & KB Editor with horizontal rules scrolling and compact middle form."""

    def __init__(
        self,
        parent: tk.Widget,
        on_save_rule: Callable[[dict[str, Any]], tuple[bool, str]] | None = None,
        on_toggle_rule: Callable[[str, bool], tuple[bool, str]] | None = None,
        on_delete_rule: Callable[[str], tuple[bool, str]] | None = None,
        on_back: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_save_rule = on_save_rule
        self.on_toggle_rule = on_toggle_rule
        self.on_delete_rule = on_delete_rule
        self.on_back = on_back
        self._rules: list[dict[str, Any]] = []

        self._build_ui()

    def _build_ui(self) -> None:
        grid = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=2, minsize=250)
        grid.columnconfigure(1, weight=4, minsize=360)
        grid.columnconfigure(2, weight=2, minsize=220)
        grid.rowconfigure(0, weight=1)

        # Left column: Rules list (vertical + horizontal scrollbars)
        left = PixelPanel(grid, title="Rules", fill=MC_PALETTE["stone_mid"], pad=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lwrap = tk.Frame(left.inner, bg=MC_PALETTE["plaque_bg"])
        lwrap.pack(fill="both", expand=True)
        self.rules_listbox = themed_listbox(lwrap, font=FONT_SMALL)
        lsb = themed_scrollbar(lwrap, command=self.rules_listbox.yview)
        lhsb = tk.Scrollbar(
            lwrap,
            orient="horizontal",
            command=self.rules_listbox.xview,
            bg=MC_PALETTE["stone_dark"],
            troughcolor=MC_PALETTE["plaque_bg"],
            activebackground=MC_PALETTE["stone_light"],
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.rules_listbox.configure(yscrollcommand=lsb.set, xscrollcommand=lhsb.set)
        lsb.pack(side="right", fill="y")
        lhsb.pack(side="bottom", fill="x")
        self.rules_listbox.pack(side="left", fill="both", expand=True)

        # Middle column: Compact rule builder (NO scrollbar, fits inside window)
        mid = PixelPanel(grid, title="Add / Edit Rule", fill=MC_PALETTE["stone_mid"], pad=8)
        mid.grid(row=0, column=1, sticky="nsew", padx=4)
        self._build_rule_form(mid.inner)

        # Right column: Atoms reference (vertical scrollbar)
        right = PixelPanel(grid, title="Atoms", fill=MC_PALETTE["stone_mid"], pad=8)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        rwrap = tk.Frame(right.inner, bg=MC_PALETTE["plaque_bg"])
        rwrap.pack(fill="both", expand=True)
        self.atoms_listbox = themed_listbox(rwrap, font=FONT_SMALL)
        rsb = themed_scrollbar(rwrap, command=self.atoms_listbox.yview)
        self.atoms_listbox.configure(yscrollcommand=rsb.set)
        rsb.pack(side="right", fill="y")
        self.atoms_listbox.pack(side="left", fill="both", expand=True)

        footer = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        footer.pack(fill="x", pady=(8, 0))
        PixelButton(
            footer,
            text="BACK TO FIELD JOURNAL",
            command=self.on_back or (lambda: None),
            width=240,
            height=44,
            tab_mode=True,
        ).pack(side="left")

    def _build_rule_form(self, parent: tk.Frame) -> None:
        self.code_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.priority_var = tk.StringVar(value="30")
        self.conditions_var = tk.StringVar()
        self.conclusions_var = tk.StringVar()
        self.sources_var = tk.StringVar(value="KB-SQLITE")
        self.remedy_var = tk.StringVar()

        fields = [
            ("Rule Code", self.code_var),
            ("Name", self.name_var),
            ("Priority", self.priority_var),
            ("Conditions (,)", self.conditions_var),
            ("Conclusions (,)", self.conclusions_var),
            ("Sources (,)", self.sources_var),
            ("Remedy", self.remedy_var),
        ]
        for idx, (label, var) in enumerate(fields):
            parent.rowconfigure(idx, weight=0)
            tk.Label(
                parent,
                text=label,
                bg=MC_PALETTE["stone_mid"],
                fg=MC_PALETTE["gold"],
                font=FONT_SMALL,
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", padx=(0, 6), pady=3)
            ent = themed_entry(parent, textvariable=var, font=FONT_SMALL)
            ent.grid(row=idx, column=1, sticky="ew", pady=3, ipady=2)

        parent.columnconfigure(1, weight=1)

        self.status_lbl = tk.Label(
            parent,
            text="",
            bg=MC_PALETTE["stone_mid"],
            fg=MC_PALETTE["green"],
            font=FONT_SMALL,
            anchor="w",
            wraplength=360,
        )
        self.status_lbl.grid(row=len(fields), column=0, columnspan=2, sticky="ew", pady=(6, 4))

        btn_row = tk.Frame(parent, bg=MC_PALETTE["stone_mid"])
        btn_row.grid(row=len(fields) + 1, column=0, columnspan=2, sticky="ew", pady=(2, 0))

        PixelButton(
            btn_row,
            text="SAVE RULE",
            command=self._save_rule,
            width=125,
            height=38,
            fg=MC_PALETTE["green"],
            tab_mode=True,
        ).pack(side="left", padx=(0, 6))

        PixelButton(
            btn_row,
            text="TOGGLE",
            command=self._toggle_rule,
            width=105,
            height=38,
            tab_mode=True,
        ).pack(side="left", padx=(0, 6))

        PixelButton(
            btn_row,
            text="DELETE",
            command=self._delete_rule,
            width=105,
            height=38,
            fg=MC_PALETTE["red"],
            tab_mode=True,
        ).pack(side="right")

    def set_data(self, rules: list[dict[str, Any]], atoms: list[str]) -> None:
        self._rules = list(rules)
        self.rules_listbox.delete(0, "end")
        for r in self._rules:
            mark = "ON" if normalize_status(r.get("status"), enabled=r.get("enabled")) == "enabled" else "OFF"
            code = r.get("rule_code", "")
            prio = r.get("priority", "")
            body = r.get("body") or ", ".join(r.get("conditions") or [])
            head = r.get("head_atom") or ", ".join(r.get("conclusions") or [])
            self.rules_listbox.insert("end", f"[{mark}] {code} (P:{prio}) IF {body} -> THEN {head}")

        self.atoms_listbox.delete(0, "end")
        for a in atoms:
            self.atoms_listbox.insert("end", str(a))

    def _selected_rule_code(self) -> str | None:
        sel = self.rules_listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        if 0 <= idx < len(self._rules):
            return str(self._rules[idx].get("rule_code") or "")
        return None

    def _save_rule(self) -> None:
        if not callable(self.on_save_rule):
            return
        try:
            prio = int(self.priority_var.get().strip() or "30")
        except ValueError:
            prio = 30
        payload = {
            "rule_code": self.code_var.get().strip(),
            "name": self.name_var.get().strip(),
            "priority": prio,
            "conditions": parse_atom_list(self.conditions_var.get()),
            "conclusions": parse_atom_list(self.conclusions_var.get()),
            "sources": parse_atom_list(self.sources_var.get()),
            "remedy": self.remedy_var.get().strip(),
        }
        ok, msg = self.on_save_rule(payload)
        self.status_lbl.config(text=msg, fg=MC_PALETTE["green"] if ok else MC_PALETTE["red"])

    def _toggle_rule(self) -> None:
        code = self._selected_rule_code()
        if not code or not callable(self.on_toggle_rule):
            return
        current = next((r for r in self._rules if r.get("rule_code") == code), {})
        current_enabled = normalize_status(current.get("status"), enabled=current.get("enabled")) == "enabled"
        ok, msg = self.on_toggle_rule(code, not current_enabled)
        self.status_lbl.config(text=msg, fg=MC_PALETTE["green"] if ok else MC_PALETTE["red"])

    def _delete_rule(self) -> None:
        code = self._selected_rule_code()
        if not code or not callable(self.on_delete_rule):
            return
        ok, msg = self.on_delete_rule(code)
        self.status_lbl.config(text=msg, fg=MC_PALETTE["green"] if ok else MC_PALETTE["red"])