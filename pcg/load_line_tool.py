"""The DC load line commands: drawing a load line and clearing it. (Moving from TemplateEdit to
LoadLineEdit when the first one is drawn is done by the mode: `mode.start_load_line()`.)

`LoadLineTool(host)`: the host (the main window) is also the parent of the dialogs and provides
`mode, doc, commit(message=)`."""
from .constants import OHM
from .dialogs import ask_numbers


class LoadLineTool:
    def __init__(self, host):
        self.host = host

    def clear(self):
        host = self.host
        if not host.mode.can_clear_load_line():
            return
        host.doc.load_line = None
        host.commit(message="DC load line cleared.")

    def draw_resistor(self):
        self._ask_and_set(
            title="Resistor Loaded DC Load Line",
            fields=[(f"Ra (k{OHM}):", ""), ("B+ voltage (V):", "")],
            make_line=lambda v: {"kind": "resistor", "ra_kohm": v[0], "b_plus_v": v[1]},
            message=lambda v: f"DC load line drawn: Ra = {v[0]:g} k{OHM}, B+ = {v[1]:g} V.")

    def draw_constant_current(self):
        self._ask_and_set(
            title="Constant Current DC Load Line",
            fields=[("Current (mA):", "")],
            make_line=lambda v: {"kind": "current", "current_ma": v[0]},
            message=lambda v: f"Constant current load line drawn at {v[0]:g} mA.")

    def _ask_and_set(self, title, fields, make_line, message):
        """Shared by both drawing commands: enter LoadLineEdit, ask for the values, store the
        line built by make_line(values), and report message(values)."""
        if not self.host.mode.start_load_line():
            return
        vals = ask_numbers(parent=self.host, title=title, fields=fields, positive=True)
        if vals is None:
            return
        self.host.doc.load_line = make_line(vals)
        self.host.commit(message=message(vals))
