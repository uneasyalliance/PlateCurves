"""The menu bar: building the menus, which menus are present in each state, and which items are
enabled. The actions call methods of the window that owns the menus (see AppMenus)."""
import os

from PySide6.QtGui import QAction, QKeySequence

from .filekinds import OPEN_KINDS
from .shortcuts import SC_CLOSE, SC_FIT, SC_QUIT, SC_SAVE, SC_SAVE_AS, SC_ZOOM_IN, SC_ZOOM_OUT
from .state import State


def add_action(parent, menu, text, slot, shortcut=None):
    """Add an item to a menu. `shortcut` is a shortcut string or a list of them."""
    act = QAction(text, parent)
    act.triggered.connect(lambda _checked=False, s=slot: s())
    if shortcut:
        keys = shortcut if isinstance(shortcut, list) else [shortcut]
        act.setShortcuts([QKeySequence(k) for k in keys])
    menu.addAction(act)
    return act


class AppMenus:
    """Builds the menu bar of `window` and keeps it right for the state. The window must have
    these methods: open_file(kind=), open_recent(path), clear_recent(), save, save_as,
    close_file, close, start_define_axes, graph_max_power_curve, clear_power_curves,
    zoom_in, zoom_out, fit_to_window, show_about, show_mouse_help, show_keyboard_help; and the
    attribute load_lines (draw_resistor(), draw_constant_current(), clear())."""

    def __init__(self, window):
        self.window = window
        w = window
        mb = w.menuBar()

        self._file_menu = file_menu = mb.addMenu("&File")
        for kind in OPEN_KINDS:  # Import graph image / Load graph template / Open load line graph
            self._add(
                menu=file_menu, text=kind.open_title, slot=lambda k=kind: w.open_file(kind=k), shortcut=kind.shortcut
            )
        self._recent_menu = file_menu.addMenu("Open Recent")
        self._save_act = self._add(menu=file_menu, text="Save", slot=w.save, shortcut=SC_SAVE)
        self._save_as_act = self._add(menu=file_menu, text="Save As...", slot=w.save_as, shortcut=SC_SAVE_AS)
        self._close_act = self._add(menu=file_menu, text="Close", slot=w.close_file, shortcut=SC_CLOSE)
        file_menu.addSeparator()
        self._add(menu=file_menu, text="Quit", slot=w.close, shortcut=SC_QUIT)

        # "Template" menu: axes and max power curve (TemplateEdit only)
        self._template_menu = graph_menu = mb.addMenu("&Template")
        self._define_axes_act = self._add(menu=graph_menu, text="Define axes", slot=w.start_define_axes)
        self._max_power_act = self._add(menu=graph_menu, text="Graph max power curve", slot=w.graph_max_power_curve)
        graph_menu.addSeparator()
        self._clear_power_act = self._add(menu=graph_menu, text="Clear max power curve", slot=w.clear_power_curves)

        # "Load Line" menu: DC load line items (TemplateEdit and LoadLineEdit)
        self._load_line_top_menu = load_menu = mb.addMenu("&Load Line")
        self._load_line_menu = load_menu.addMenu("Draw DC Load Line")
        self._add(menu=self._load_line_menu, text="Resistor Loaded", slot=w.load_lines.draw_resistor)
        self._add(menu=self._load_line_menu, text="Constant Current", slot=w.load_lines.draw_constant_current)
        # Same idea as "Define axes": a plain disabled item stands in for the submenu when
        # drawing isn't available.
        self._draw_off_act = QAction("Draw DC Load Line", w)
        self._draw_off_act.setEnabled(False)
        load_menu.addAction(self._draw_off_act)
        self._clear_load_line_act = self._add(menu=load_menu, text="Clear DC load line", slot=w.load_lines.clear)

        self._view_menu = view_menu = mb.addMenu("&View")
        self._add(menu=view_menu, text="Zoom In", slot=w.zoom_in, shortcut=SC_ZOOM_IN)
        self._add(menu=view_menu, text="Zoom Out", slot=w.zoom_out, shortcut=SC_ZOOM_OUT)
        self._add(menu=view_menu, text="Fit to Window", slot=w.fit_to_window, shortcut=SC_FIT)

        self._help_menu = help_menu = mb.addMenu("&Help")
        self._add(menu=help_menu, text="About Plate Curve Grapher", slot=w.show_about)
        self._add(menu=help_menu, text="Mouse", slot=w.show_mouse_help)
        self._add(menu=help_menu, text="Keyboard", slot=w.show_keyboard_help)

    def _add(self, menu, text, slot, shortcut=None):
        return add_action(parent=self.window, menu=menu, text=text, slot=slot, shortcut=shortcut)

    def rebuild_recent(self, paths):
        """Fill File > Open Recent with these file paths."""
        w = self.window
        self._recent_menu.clear()
        for p in paths:
            act = QAction(os.path.basename(p).replace("&", "&&"), w)
            act.setStatusTip(p)
            act.setToolTip(p)
            act.triggered.connect(lambda _checked=False, path=p: w.open_recent(path))
            self._recent_menu.addAction(act)
        if paths:
            self._recent_menu.addSeparator()
            clear_act = QAction("Clear Recent", w)
            clear_act.triggered.connect(lambda _checked=False: w.clear_recent())
            self._recent_menu.addAction(clear_act)
        self._recent_menu.setEnabled(bool(paths))

    def update(self, state, doc, can_save, can_save_as):
        """Show/hide and enable/gray out the state-dependent menu items.

        "Template" menu:   present only in TemplateEdit
        "Load Line" menu:  present in TemplateEdit and LoadLineEdit
        "View" menu:       present in every state except Empty
        """
        tmpl = state == State.TEMPLATE_EDIT
        load = state == State.LOAD_LINE_EDIT
        has_axes = doc.axes is not None

        self._refresh_menubar(state)

        # Template menu
        self._define_axes_act.setEnabled(tmpl and not has_axes)
        self._max_power_act.setEnabled(tmpl and has_axes)
        self._clear_power_act.setEnabled(tmpl and doc.power_watts is not None)

        # Load Line menu. Drawing needs axes (in TemplateEdit, choosing it moves to LoadLineEdit).
        can_draw = (tmpl or load) and has_axes
        self._load_line_menu.setEnabled(can_draw)
        self._load_line_menu.menuAction().setEnabled(can_draw)
        self._load_line_menu.menuAction().setVisible(can_draw)
        self._draw_off_act.setVisible(not can_draw)
        self._clear_load_line_act.setEnabled(load and doc.load_line is not None)

        # Save: any non-Empty state, only while the file has unsaved changes, and never for a
        # template without axes defined
        self._save_act.setEnabled(can_save)
        self._save_as_act.setEnabled(can_save_as)
        # Close: available whenever a file is open
        self._close_act.setEnabled(state != State.EMPTY)

    def _refresh_menubar(self, state):
        """Put exactly the menus for the state on the menu bar, in order.

        Menus are really added to / removed from the menu bar (rather than just hidden)
        because hiding top-level menus is not reliable on every platform."""
        tmpl = state == State.TEMPLATE_EDIT
        load = state == State.LOAD_LINE_EDIT
        wanted = [self._file_menu]
        if tmpl:
            wanted.append(self._template_menu)
        if tmpl or load:
            wanted.append(self._load_line_top_menu)
        if state != State.EMPTY:
            wanted.append(self._view_menu)
        wanted.append(self._help_menu)

        mb = self.window.menuBar()
        if mb.actions() == [m.menuAction() for m in wanted]:
            return
        for act in mb.actions():
            mb.removeAction(act)
        for m in wanted:
            m.menuAction().setVisible(True)
            mb.addMenu(m)
