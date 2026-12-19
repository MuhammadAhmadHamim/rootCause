from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from gui.theme import (
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SMALL,
    MC_PALETTE,
    PixelButton,
    PixelPanel,
    themed_listbox,
    themed_scrollbar,
)


class ResultsView(tk.Frame):
    """Inference Rules, Proof Trace, and SAT/CNF Verification view."""

    def __init__(
        self,
        parent: tk.Widget,
        on_back: Callable[[], None],
        on_export_json: Callable[[], None] | None = None,
        on_export_csv: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=MC_PALETTE["stone_mid"])
        self.on_back = on_back
        self.on_export_json = on_export_json
        self.on_export_csv = on_export_csv
        self._traces: list[dict[str, Any]] = []
        self._last_payload: dict[str, Any] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        header_tab_bar = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        header_tab_bar.pack(fill="x", pady=(0, 8))
        header_tab = PixelButton(
            header_tab_bar,
            text="PROOF TRACE, FIRED RULES & SAT VERIFICATION",
            command=lambda: None,
            width=360,
            height=42,
            fg=MC_PALETTE["gold"],
            tab_mode=True,
        )
        header_tab.set_selected(True)
        header_tab.pack(side="left")

        body = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2, minsize=270)
        body.columnconfigure(1, weight=3, minsize=400)
        body.rowconfigure(0, weight=1)

        left = PixelPanel(body, title="Fired Rules", fill=MC_PALETTE["stone_mid"], pad=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        list_wrap = tk.Frame(left.inner, bg=MC_PALETTE["plaque_bg"])
        list_wrap.pack(fill="both", expand=True)
        self.rule_listbox = themed_listbox(list_wrap, font=FONT_BODY_BOLD)
        sb = themed_scrollbar(list_wrap, command=self.rule_listbox.yview)
        self.rule_listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.rule_listbox.pack(side="left", fill="both", expand=True)
        self.rule_listbox.bind("<<ListboxSelect>>", self._on_select_rule)

        right = tk.Frame(body, bg=MC_PALETTE["stone_mid"])
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.rowconfigure(0, weight=2)
        right.rowconfigure(1, weight=3)
        right.columnconfigure(0, weight=1)

        just_panel = PixelPanel(right, title="Rule Justification", fill=MC_PALETTE["stone_mid"], pad=8)
        just_panel.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        just_wrap = tk.Frame(just_panel.inner, bg=MC_PALETTE["plaque_bg"])
        just_wrap.pack(fill="both", expand=True)
        self.detail_box = tk.Text(
            just_wrap,
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["text"],
            font=FONT_BODY,
            relief="flat",
            wrap="word",
            state="disabled",
            padx=10,
            pady=8,
            highlightthickness=1,
            highlightbackground="#787B82",
        )
        just_sb = themed_scrollbar(just_wrap, command=self.detail_box.yview)
        self.detail_box.configure(yscrollcommand=just_sb.set)
        just_sb.pack(side="right", fill="y")
        self.detail_box.pack(side="left", fill="both", expand=True)

        sat_panel = PixelPanel(right, title="SAT / CNF Verification", fill=MC_PALETTE["stone_mid"], pad=8)
        sat_panel.grid(row=1, column=0, sticky="nsew")
        sat_wrap = tk.Frame(sat_panel.inner, bg=MC_PALETTE["plaque_bg"])
        sat_wrap.pack(fill="both", expand=True)
        self.sat_box = tk.Text(
            sat_wrap,
            bg=MC_PALETTE["plaque_bg"],
            fg=MC_PALETTE["text"],
            font=FONT_SMALL,
            relief="flat",
            wrap="word",
            state="disabled",
            padx=10,
            pady=8,
            highlightthickness=1,
            highlightbackground="#787B82",
        )
        sat_sb = themed_scrollbar(sat_wrap, command=self.sat_box.yview)
        self.sat_box.configure(yscrollcommand=sat_sb.set)
        sat_sb.pack(side="right", fill="y")
        self.sat_box.pack(side="left", fill="both", expand=True)

        footer = tk.Frame(self, bg=MC_PALETTE["stone_mid"])
        footer.pack(fill="x", pady=(10, 0))
        tk.Frame(footer, bg=MC_PALETTE["stone_rim"], height=2).pack(fill="x", pady=(0, 2))

        footer_tabs = tk.Frame(footer, bg=MC_PALETTE["stone_mid"])
        footer_tabs.pack(fill="x")

        back_tab = PixelButton(
            footer_tabs,
            text="BACK TO FIELD JOURNAL",
            command=self.on_back,
            width=240,
            height=46,
            fg=MC_PALETTE["text"],
            tab_mode=True,
        )
        back_tab.set_selected(True)
        back_tab.pack(side="left")

        export_tab = PixelButton(
            footer_tabs,
            text="EXPORT REPORT",
            command=self._export_clicked,
            width=210,
            height=46,
            fg=MC_PALETTE["gold"],
            tab_mode=True,
        )
        export_tab.pack(side="right")

    def _export_clicked(self) -> None:
        if callable(self.on_export_json):
            self.on_export_json()
        elif callable(self.on_export_csv):
            self.on_export_csv()

    @staticmethod
    def build_trace_lines(payload: dict[str, Any]) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for idx, item in enumerate(payload.get("trace") or [], start=1):
            if isinstance(item, dict):
                code = item.get("rule_code") or f"RULE-{idx}"
                atom = item.get("derived_atom") or ""
                msg = item.get("message") or ""
                out.append(("trace", f"[{idx}] {code} -> {atom} {msg}".strip()))
        return out

    def render_payload(self, payload: dict[str, Any]) -> None:
        self.set_results(payload)

    def set_results(self, payload: dict[str, Any]) -> None:
        self._last_payload = payload or {}
        self._traces = [t for t in (self._last_payload.get("trace") or []) if isinstance(t, dict)]
        self.rule_listbox.delete(0, "end")
        for idx, item in enumerate(self._traces, start=1):
            code = item.get("rule_code") or f"RULE-{idx}"
            atom = item.get("derived_atom") or ""
            self.rule_listbox.insert("end", f"[{idx}] {code} -> {atom}".strip())

        if self._traces:
            self.rule_listbox.selection_set(0)
            self._show_trace(self._traces[0])
        else:
            self._set_text(self.detail_box, str(self._last_payload.get("proof_text") or "No rules fired yet."))

        self._render_verification(self._last_payload.get("verification") or {})

    def _render_verification(self, verify: dict[str, Any]) -> None:
        sat = verify.get("satisfiable")
        ent = verify.get("entailment_verified")
        solver = verify.get("solver_name", "none")
        clauses = verify.get("clause_count", 0)
        contradictions = verify.get("contradictions") or []
        notes = verify.get("notes") or []
        log_text = str(verify.get("conversion_log_text") or "").strip()

        lines = [
            f"Solver: {solver} | Clauses: {clauses}",
            f"KB + Facts Satisfiable (SAT): {sat}",
            f"Conclusion Entailment Verified: {ent}",
        ]
        if contradictions:
            lines.append("Contradictions: " + ", ".join(str(c) for c in contradictions))
        if notes:
            lines.append("Notes: " + " | ".join(str(n) for n in notes))
        if log_text:
            lines.append("\n--- CNF / Solver Log ---\n" + log_text)
        self._set_text(self.sat_box, "\n".join(lines))

    def _on_select_rule(self, _event: tk.Event[tk.Misc]) -> None:
        sel = self.rule_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self._traces):
            self._show_trace(self._traces[idx])

    def _show_trace(self, item: dict[str, Any]) -> None:
        lines = [
            f"Rule Code: {item.get('rule_code', '--')}",
            f"Derived Atom: {item.get('derived_atom', '--')}",
            f"Sources: {item.get('source_codes') or item.get('sources') or '--'}",
            f"Message: {item.get('message', '--')}",
        ]
        self._set_text(self.detail_box, "\n".join(lines))

    @staticmethod
    def _set_text(widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")