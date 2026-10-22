"""The DC load line commands: drawing a load line and clearing it. It belongs to `LoadLineMode`, which
checks that the commands are allowed (and moves to Load Line mode from Template mode first).

`LoadLineTool(host)`: the host (the main window) is also the parent of the dialogs and provides
`doc`, `view` and `commit(message=)`. The view tells where scene points and screen positions are in its
viewport (`viewport_point(x, y)` and `viewport_point_of_global(global_pos)`, both as (x, y))."""
from .constants import OHM
from .dialogs import ask_numbers
from .geometry import clip_segment, point_segment_distance

NEAR_LINE_PIXELS = 6  # how close (screen pixels) the pointer must be to count as on the load line


class LoadLineTool:
    def __init__(self, host):
        self.host = host

    def clear(self):
        self.host.doc.load_line = None
        self.host.commit(message="DC load line cleared.")

    def near(self, global_pos):
        """True if the screen position is within NEAR_LINE_PIXELS of the part of the load line that is
        drawn (the part inside the plot rectangle)."""
        doc, view = self.host.doc, self.host.view
        if doc.load_line is None or doc.axes is None:
            return False
        axes = doc.axes
        (v1, i1), (v2, i2) = doc.load_line_data_ends()
        x_lo, y_lo, x_hi, y_hi = axes.data_range()
        seg = clip_segment(x1=v1, y1=i1, x2=v2, y2=i2, left=x_lo, top=y_lo, right=x_hi, bottom=y_hi)
        if seg is None:
            return False
        start = view.viewport_point(*axes.to_image(volts=seg[0], ma=seg[1]))
        end = view.viewport_point(*axes.to_image(volts=seg[2], ma=seg[3]))
        here = view.viewport_point_of_global(global_pos)
        return point_segment_distance(point=here, start=start, end=end) <= NEAR_LINE_PIXELS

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
        """Shared by both drawing commands: ask for the values, store the
        line built by make_line(values), and report message(values)."""
        vals = ask_numbers(parent=self.host, title=title, fields=fields, positive=True)
        if vals is None:
            return
        self.host.doc.load_line = make_line(vals)
        self.host.commit(message=message(vals))
