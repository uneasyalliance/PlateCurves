"""The DC load line commands: drawing a load line (which moves the document from TemplateEdit to
LoadLineEdit) and clearing it.

`LoadLineTool(host)`: the host (the main window) is also the parent of the dialogs and provides
`state, doc, image, save(), set_state(state), set_modified(modified), commit(message=)`."""
from PySide6.QtWidgets import QMessageBox

from .constants import OHM
from .dialogs import ask_numbers
from .state import State

# Window title name of a load line graph that has not been saved yet
UNTITLED_GRAPH = "(Untitled load line graph)"


class LoadLineTool:
    def __init__(self, host):
        self.host = host

    def clear(self):
        host = self.host
        if host.state != State.LOAD_LINE_EDIT or host.doc.load_line is None:
            return
        host.doc.load_line = None
        host.commit(message="DC load line cleared.")

    def draw_resistor(self):
        self._ask_and_set(
            title="Resistor Loaded DC Load Line",
            fields=[(f"Ra (k{OHM}):", ""), ("B+ voltage (V):", "")],
            make_line=lambda v: {"kind": "resistor", "ra_kohm": v[0], "b_plus_v": v[1]},
            message=lambda v: f"DC load line drawn: Ra = {v[0]:g} k{OHM}, B+ = {v[1]:g} V.",
        )

    def draw_constant_current(self):
        self._ask_and_set(
            title="Constant Current DC Load Line",
            fields=[("Current (mA):", "")],
            make_line=lambda v: {"kind": "current", "current_ma": v[0]},
            message=lambda v: f"Constant current load line drawn at {v[0]:g} mA.",
        )

    def enter_load_line_edit(self):
        """Drawing a load line moves TemplateEdit -> LoadLineEdit (before any dialog is shown).
        Returns False if a load line can't be drawn in the current state."""
        host = self.host
        if host.state == State.EMPTY or host.image is None or host.doc.axes is None:
            return False
        if host.state == State.TEMPLATE_EDIT and not self._leave_template_edit():
            return False
        return True

    def _leave_template_edit(self):
        """TemplateEdit -> LoadLineEdit. Offers to save a modified template first; from then on
        the document is an untitled load line graph until it is saved. Returns False if the
        user cancelled (or cancelled the save), in which case nothing changes."""
        host = self.host
        doc = host.doc
        unsaved = doc.modified
        if unsaved:
            answer = QMessageBox.question(
                host,
                "Save template?",
                f"{doc.title_name} has been modified.\n"
                "Do you want to save it as a template before drawing a load line?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                host.save()
                if doc.modified:
                    return False  # the save was cancelled or failed
                unsaved = False
            else:
                doc.base_template = None  # the saved template (if any) no longer matches
        doc.title_name = UNTITLED_GRAPH
        host.set_state(State.LOAD_LINE_EDIT)
        # Template changes that weren't saved are carried into the new load line graph
        host.set_modified(unsaved)
        return True

    def _ask_and_set(self, title, fields, make_line, message):
        """Shared by both drawing commands: enter LoadLineEdit, ask for the values, store the
        line built by make_line(values), and report message(values)."""
        if not self.enter_load_line_edit():
            return
        vals = ask_numbers(parent=self.host, title=title, fields=fields, positive=True)
        if vals is None:
            return
        self.host.doc.load_line = make_line(vals)
        self.host.commit(message=message(vals))
