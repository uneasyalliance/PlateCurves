"""Tests of the text of the side panel's data readout (pcg/graph_data.py): what it shows, in which order, and when it
shows nothing. No Qt."""
from helpers import Checks, limits
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.graph_data import graph_data_text
from pcg.load_line_model import LoadLine

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
power = STR.READOUT_LIMIT.format(name="Max power", value=STR.watts(12.5))
voltage = STR.READOUT_LIMIT.format(name="Max voltage", value=STR.volts(250))
current = STR.READOUT_LIMIT.format(name="Max current", value=STR.milliamps(60))
resistor = [
        STR.READOUT_RESISTOR_RA.format(ra=STR.kilohms(2)),
        STR.READOUT_RESISTOR_B_PLUS.format(b_plus=STR.volts(300))]


def lines(*groups):
    """The readout made of these groups of lines (a blank line between groups)."""
    return "\n\n".join("\n".join(group) for group in groups)


check(graph_data_text(Document()) is None, "nothing defined: nothing to show")
check(graph_data_text(Document(axes=cal)) is None, "axes alone have no values to show")

# the limits, in the order power, voltage, current, whichever are defined (hidden ones too)
check(graph_data_text(Document(axes=cal, limits=limits(power=12.5))) == power, "one limit")
check(graph_data_text(Document(axes=cal, limits=limits(current=60.0, voltage=250.0, power=12.5)))
      == lines([power, voltage, current]), "all three, always in the same order")
check(graph_data_text(Document(axes=cal, limits=limits(voltage=250.0, hidden=("voltage",)))) == voltage,
      "a hidden limit is still defined")

# the load line after the limits; a constant current line has its own wording
resistor_line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
check(graph_data_text(Document(axes=cal, load_line=resistor_line)) == lines(resistor), "resistor line")
check(graph_data_text(Document(axes=cal, load_line=LoadLine.constant_current(current_ma=5.0)))
      == STR.READOUT_CONSTANT_CURRENT.format(current=STR.milliamps(5)), "constant current line")
check(graph_data_text(Document(axes=cal, limits=limits(power=12.5), load_line=resistor_line))
      == lines([power], resistor), "limits, then the load line")

# the operating point last, or the preview while it is being chosen
resistor_line.operating_point_plate_V = 200.0
reading = [resistor_line.readout_text(cal, 200.0)]
doc = Document(axes=cal, limits=limits(power=12.5, voltage=250.0, current=60.0), load_line=resistor_line)
check(graph_data_text(doc) == lines([power, voltage, current], resistor, reading), "all groups in the defining order")
preview = [resistor_line.readout_text(cal, 150.0)]
check(graph_data_text(doc, operating_preview=150.0) == lines([power, voltage, current], resistor, preview),
      "the preview replaces the operating point")
resistor_line.operating_point_plate_V = None
check(graph_data_text(doc, operating_preview=150.0) == lines([power, voltage, current], resistor, preview),
      "the preview shows with no operating point")
check(graph_data_text(doc) == lines([power, voltage, current], resistor), "and goes away")
check(graph_data_text(Document(load_line=resistor_line)) == lines(resistor),
      "no axes: the operating point can't be read")

check.finish()
