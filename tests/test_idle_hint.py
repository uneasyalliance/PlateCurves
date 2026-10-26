"""Tests of the hint for what to do next (pcg/idle_hint.py): it follows what the document has, not a stage. No Qt."""
from helpers import Checks
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.idle_hint import idle_hint
from pcg.load_line_model import LoadLine

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)

check(idle_hint(Document(), image_open=False) == STR.HINT_NO_FILE, "nothing open")
check(idle_hint(Document(), image_open=True) == STR.HINT_NO_AXES, "an image, no axes")
check(idle_hint(Document(axes=cal), image_open=True) == STR.HINT_AXES, "axes, no load line")
check(idle_hint(Document(axes=cal, load_line=line), image_open=True) == STR.HINT_LOAD_LINE, "a load line")
line.operating_point_plate_V = 200.0
check(idle_hint(Document(axes=cal, load_line=line), image_open=True) == STR.HINT_LOAD_LINE,
      "the grid tangents and the operating point come in either order: the hint does not change")
check(len({STR.HINT_NO_FILE, STR.HINT_NO_AXES, STR.HINT_AXES, STR.HINT_LOAD_LINE}) == 4, "four different hints")

check.finish()
