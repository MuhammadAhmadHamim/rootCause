from __future__ import annotations

import re
import tkinter as tk
from typing import Any, Callable

from gui.theme import (
    FONT_BODY,
    FONT_SMALL,
    FONT_TINY,
    MC_PALETTE,
    PixelButton,
    PixelPanel,
    PixelScrollFrame,
    themed_entry,
    themed_listbox,
    themed_scrollbar,
    themed_text,
)

# If your rules.status column uses other words, change them here (one place).
STATUS_ACTIVE = "active"
STATUS_DISABLED = "disabled"
DEFAULT_PRIORITY = "30"

_ATOM_SPLIT = re.compile(r"\s+AND\s+|\s*[,;\n\u2227&]\s*", re.IGNORECASE)


def parse_atom_list(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """'A AND B, C' -> ['A', 'B', 'C'] (de-duplicated, order kept)."""
    if raw is None:
        return []
    parts = [str(p) for p in raw] if isinstance(raw, (list, tuple)) else _ATOM_SPLIT.split(str(raw))
    out: list[str] = []
    for part in parts:
        atom = part.strip()
        if atom and atom not in out:
            out.append(atom)
    return out


def normalize_status(raw: Any) -> str:
    value = str(raw or "").strip().lower()
    return STATUS_ACTIVE if value in ("", STATUS_ACTIVE) else STATUS_DISABLED


class AdminView(tk.Frame):
    """Rule manager: browse, create, edit and enable/disable rules (admin only).

    Rule dict used by the callbacks:
      rule_code, module, head_atom, body ("A AND B"), priority, status,
      source_codes, explanation_template
    """

    def __init__(
        self,
        parent: tk.Widget,
        on_save_rule: Callable[[dict[str, Any]], tuple[bool, str]] | None = None,
        on_toggle_rule: Callable[[str, str], tuple[bool, str]] | None = None,
        on_reload_kb: Callable[[], list[dict[str, Any]]] | None = None,
        on_list_atoms: Callable[[], list[str]] | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_save_rule = on_save_rule
        self.on_toggle_rule = on_toggle_rule
        self.on_reload_kb = on_reload_kb
        self.on_list_atoms = on_list_atoms

        self.rules: list[dict[str, Any]] = []
        self.filtered: list[dict[str, Any]] = []
        self.atom_names: list[str] = []
        self.atom_filtered: list[str] = []
        self.is_unlocked = False
        self._editing_existing = False

        panel = PixelPanel(self, title="Admin Settings - Rule Manager", fill=MC_PALETTE["stone_mid"], pad=12)
        panel.pack(fill="both", expand=True)
        inner = panel.inner

        # ---- top bar -------------------------------------------------------
        top = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        top.pack(fill="x", pady=(0, 8))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._apply_filter())
        self.search_entry = themed_entry(top, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=4)

        self.count_lbl = tk.Label(top, text="0 rules", bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["muted"], font=FONT_SMALL)
        self.count_lbl.pack(side="left", padx=(0, 8))

        self.reload_btn = PixelButton(top, text="RELOAD KB", command=self._reload, width=130, height=34, fg=MC_PALETTE["gold"])
        self.reload_btn.pack(side="left", padx=(0, 8))

        self.lock_lbl = tk.Label(
            top, text="* Not available for current user", bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["red"], font=FONT_SMALL, padx=8, pady=6,
        )
        self.lock_lbl.pack(side="right")

        # ---- three columns: rule list | form | atom picker -----------------
        cols = tk.Frame(inner, bg=MC_PALETTE["stone_mid"])
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=1, minsize=260)
        cols.columnconfigure(1, weight=0, minsize=370)
        cols.columnconfigure(2, weight=0, minsize=230)
        cols.rowconfigure(0, weight=1)

        self._build_rule_list(cols)
        self._build_form(cols)
        self._build_atom_picker(cols)

        self.set_role_access(False)

    # ------------------------------------------------------------- UI builders
    def _build_rule_list(self, cols: tk.Frame) -> None:
        left = tk.Frame(cols, bg=MC_PALETTE["plaque_bg"], relief="sunken", bd=3)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.listbox = themed_listbox(left)
        bar = themed_scrollbar(left, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

    def _label(self, parent: tk.Widget, text: str) -> None:
        tk.Label(parent, text=text, bg=MC_PALETTE["stone_mid"], fg=MC_PALETTE["text"], font=FONT_SMALL).pack(anchor="w")

    def _build_form(self, cols: tk.Frame) -> None:
        scroll = PixelScrollFrame(cols)
        scroll.grid(row=0, column=1, sticky="nsew", padx=(0, 8))
        form = scroll.inner

        self.code_var = tk.StringVar()
        self.module_var = tk.StringVar()
        self.head_var = tk.StringVar()
        self.priority_var = tk.StringVar(value=DEFAULT_PRIORITY)
        self.status_var = tk.StringVar(value=STATUS_ACTIVE)
        self.sources_var = tk.StringVar()

        self._label(form, "Rule Code (unique, e.g. T-EB-01)")
        self.code_entry = themed_entry(form, textvariable=self.code_var, font=FONT_SMALL)
        self.code_entry.pack(fill="x", pady=(2, 6), ipady=3)

        self._label(form, "Module")
        self.module_entry = themed_entry(form, textvariable=self.module_var, font=FONT_SMALL)
        self.module_entry.pack(fill="x", pady=(2, 6), ipady=3)

        self._label(form, "THEN (head atom)")
        self.head_entry = themed_entry(form, textvariable=self.head_var, font=FONT_SMALL)
        self.head_entry.pack(fill="x", pady=(2, 6), ipady=3)

        self._label(form, "IF (condition atoms, separated by AND)")
        self.body_box = themed_text(form, height=3)
        self.body_box.pack(fill="x", pady=(2, 6))

        row = tk.Frame(form, bg=MC_PALETTE["stone_mid"])
        row.pack(fill="x", pady=(0, 6))
        left = tk.Frame(row, bg=MC_PALETTE["stone_mid"])
        left.pack(side="left", fill="x", expand=True, padx=(0, 6))
        right = tk.Frame(row, bg=MC_PALETTE["stone_mid"])
        right.pack(side="left", fill="x", expand=True)
        self._label(left, "Priority")
        self.priority_entry = themed_entry(left, textvariable=self.priority_var, font=FONT_SMALL)
        self.priority_entry.pack(fill="x", pady=(2, 0), ipady=3)
        self._label(right, "Status")
        self.status_entry = themed_entry(right, textvariable=self.status_var, font=FONT_SMALL)
        self.status_entry.pack(fill="x", pady=(2, 0), ipady=3)

        self._label(form, "Sources")
        self.sources_entry = themed_entry(form, textvariable=self.sources_var, font=FONT_SMALL)
        self.sources_entry.pack(fill="x", pady=(2, 6), ipady=3)

        self._label(form, "Explanation Template")
        self.explanation_box = themed_text(form, height=4)
        self.explanation_box.pack(fill="x", pady=(2, 8))

        btns = tk.Frame(form, bg=MC_PALETTE["stone_mid"])
        btns.pack(fill="x", pady=(0, 6))
        self.save_btn = PixelButton(btns, text="SAVE RULE", command=self._save_rule, width=110, height=34, fg=MC_PALETTE["green"])
        self.save_btn.pack(side="left", padx=(0, 6))
        self.new_btn = PixelButton(btns, text="NEW", command=self._clear_form, width=76, height=34, fg=MC_PALETTE["gold"])
        self.new_btn.pack(side="left", padx=(0, 6))
        self.toggle_btn = PixelButton(btns, text="TOGGLE", command=self._toggle_status, width=96, height=34, fg=MC_PALETTE["text"])
        self.toggle_btn.pack(side="right")

        self.msg_lbl = tk.Label(
            form, text="", bg=MC_PALETTE["plaque_bg"], fg=MC_PALETTE["muted"],
            font=FONT_TINY, wraplength=340, justify="left", padx=6, pady=6,
        )
        self.msg_lbl.pack(fill="x")

    def _build_atom_picker(self, cols: tk.Frame) -> None:
        picker = PixelPanel(cols, title="Atoms", fill=MC_PALETTE["stone_mid"], pad=8)
        picker.grid(row=0, column=2, sticky="nsew")
        inner = picker.inner

        self.atom_search_var = tk.StringVar()
        self.atom_search_var.trace_add("write", lambda *_: self._filter_atoms())
        themed_entry(inner, textvariable=self.atom_search_var, font=FONT_SMALL).pack(fill="x", pady=(0, 6), ipady=3)

        box = tk.Frame(inner, bg=MC_PALETTE["plaque_bg"], relief="sunken", bd=2)
        box.pack(fill="both", expand=True)
        self.atom_listbox = themed_listbox(box, font=FONT_TINY)
        bar = themed_scrollbar(box, command=self.atom_listbox.yview)
        self.atom_listbox.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.atom_listbox.pack(side="left", fill="both", expand=True)
        self.atom_listbox.bind("<Double-Button-1>", self._insert_atom_into_body)

    # --------------------------------------------------------- state & actions
    def set_role_access(self, unlocked: bool) -> None:
        self.is_unlocked = unlocked
        if unlocked:
            self.lock_lbl.config(text="ADMIN UNLOCKED", fg=MC_PALETTE["green"])
        else:
            self.lock_lbl.config(text="* Not available for current user", fg=MC_PALETTE["red"])
        state = "normal" if unlocked else "disabled"
        for entry in (
            self.code_entry, self.module_entry, self.head_entry,
            self.priority_entry, self.status_entry, self.sources_entry,
        ):
            entry.configure(state=state)
        for box in (self.body_box, self.explanation_box):
            box.configure(state=state)
        for btn in (self.save_btn, self.new_btn, self.toggle_btn):
            btn.set_locked(not unlocked, reason_fg=MC_PALETTE["muted"], block_click=True)

    def show_message(self, message: str, ok: bool = True) -> None:
        self.msg_lbl.config(text=message, fg=MC_PALETTE["green"] if ok else MC_PALETTE["red"])

    def set_rules(self, rules: list[dict[str, Any]]) -> None:
        self.rules = list(rules)
        self._apply_filter()

    def refresh(self) -> None:
        if self.on_list_atoms is not None:
            self.atom_names = list(self.on_list_atoms())
            self._filter_atoms()
        self._reload()

    def _reload(self) -> None:
        if self.on_reload_kb is None:
            return
        rules = self.on_reload_kb()
        self.set_rules(rules)
        self.show_message(f"Loaded {len(self.rules)} rules.", ok=True)

    def _apply_filter(self) -> None:
        needle = self.search_var.get().strip().lower()
        if not needle:
            self.filtered = list(self.rules)
        else:
            self.filtered = [
                r for r in self.rules
                if needle in " ".join(
                    str(r.get(k, "")) for k in ("rule_code", "module", "head_atom", "body", "status")
                ).lower()
            ]
        self.listbox.delete(0, "end")
        for r in self.filtered:
            status = normalize_status(r.get("status"))
            mark = "ON " if status == STATUS_ACTIVE else "OFF"
            self.listbox.insert("end", f"[{mark}] {r.get('rule_code', '')} -> {r.get('head_atom', '')}")
        self.count_lbl.config(text=f"{len(self.filtered)} rules")

    def _filter_atoms(self) -> None:
        needle = self.atom_search_var.get().strip().lower()
        self.atom_filtered = [a for a in self.atom_names if not needle or needle in a.lower()]
        self.atom_listbox.delete(0, "end")
        for atom in self.atom_filtered:
            self.atom_listbox.insert("end", atom)

    def _insert_atom_into_body(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        if not self.is_unlocked:
            return
        sel = self.atom_listbox.curselection()
        if not sel:
            return
        atom = self.atom_filtered[sel[0]]
        current = self.body_box.get("1.0", "end").strip()
        updated = f"{current} AND {atom}" if current else atom
        self.body_box.delete("1.0", "end")
        self.body_box.insert("1.0", updated)

    def _on_select(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        sel = self.listbox.curselection()
        if not sel or sel[0] >= len(self.filtered):
            return
        rule = self.filtered[sel[0]]
        self._editing_existing = True
        prev_state = "normal" if self.is_unlocked else "disabled"

        for entry in (
            self.code_entry, self.module_entry, self.head_entry,
            self.priority_entry, self.status_entry, self.sources_entry,
        ):
            entry.configure(state="normal")
        for box in (self.body_box, self.explanation_box):
            box.configure(state="normal")

        self.code_var.set(str(rule.get("rule_code", "")))
        self.module_var.set(str(rule.get("module", "")))
        self.head_var.set(str(rule.get("head_atom", "")))
        self.priority_var.set(str(rule.get("priority", DEFAULT_PRIORITY)))
        self.status_var.set(normalize_status(rule.get("status")))
        self.sources_var.set(str(rule.get("source_codes", "")))

        self.body_box.delete("1.0", "end")
        self.body_box.insert("1.0", str(rule.get("body", "")))
        self.explanation_box.delete("1.0", "end")
        self.explanation_box.insert("1.0", str(rule.get("explanation_template", "")))

        for entry in (
            self.code_entry, self.module_entry, self.head_entry,
            self.priority_entry, self.status_entry, self.sources_entry,
        ):
            entry.configure(state=prev_state)
        for box in (self.body_box, self.explanation_box):
            box.configure(state=prev_state)

    def _clear_form(self) -> None:
        if not self.is_unlocked:
            return
        self._editing_existing = False
        self.code_var.set("")
        self.module_var.set("")
        self.head_var.set("")
        self.priority_var.set(DEFAULT_PRIORITY)
        self.status_var.set(STATUS_ACTIVE)
        self.sources_var.set("")
        self.body_box.delete("1.0", "end")
        self.explanation_box.delete("1.0", "end")

    def _save_rule(self) -> None:
        if not self.is_unlocked or self.on_save_rule is None:
            return
        payload = {
            "rule_code": self.code_var.get().strip(),
            "module": self.module_var.get().strip(),
            "head_atom": self.head_var.get().strip(),
            "body": self.body_box.get("1.0", "end").strip(),
            "priority": self.priority_var.get().strip(),
            "status": normalize_status(self.status_var.get()),
            "source_codes": self.sources_var.get().strip(),
            "explanation_template": self.explanation_box.get("1.0", "end").strip(),
        }
        ok, msg = self.on_save_rule(payload)
        self.show_message(msg, ok=ok)
        if ok:
            self._reload()

    def _toggle_status(self) -> None:
        if not self.is_unlocked or self.on_toggle_rule is None:
            return
        code = self.code_var.get().strip()
        if not code:
            self.show_message("* Select or enter a rule code first.", ok=False)
            return
        current = normalize_status(self.status_var.get())
        next_status = STATUS_DISABLED if current == STATUS_ACTIVE else STATUS_ACTIVE
        ok, msg = self.on_toggle_rule(code, next_status)
        self.show_message(msg, ok=ok)
        if ok:
            self.status_var.set(next_status)
            self._reload()