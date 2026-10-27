"""Tests of the data of the side panel's readout (pcg/graph_data.py): the groups, their rows, their order, and when
there is nothing to show. No Qt."""
from helpers import Checks, limits
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.graph_data import graph_data_groups
from pcg.load_line_model import LoadLine

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
power = ("Max plate dissipation", STR.watts(12.5))
voltage = ("Max plate voltage", STR.volts(250))
current = ("Max plate current", STR.milliamps(60))
all_limits = (STR.READOUT_HEADING_LIMITS, [power, voltage, current])
resistor = (STR.READOUT_HEADING_LOAD_LINE, [
        (STR.READOUT_Ra, STR.kilohms(2)),
        (STR.READOUT_B_PLUS, STR.volts(300))])


check(graph_data_groups(Document()) == [], "nothing defined: nothing to show")
check(graph_data_groups(Document(axes=cal)) == [], "axes alone have no values to show")

# the limits, in the order power, voltage, current, whichever are defined (hidden ones too)
check(graph_data_groups(Document(axes=cal, limits=limits(power=12.5))) == [(STR.READOUT_HEADING_LIMITS, [power])],
      "one limit")
check(graph_data_groups(Document(axes=cal, limits=limits(current=60.0, voltage=250.0, power=12.5))) == [all_limits],
      "all three, always in the same order")
check(graph_data_groups(Document(axes=cal, limits=limits(voltage=250.0, hidden=("voltage",))))
      == [(STR.READOUT_HEADING_LIMITS, [voltage])], "a hidden limit is still defined")

# the load line after the limits; a constant current line has its own row
resistor_line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
check(graph_data_groups(Document(axes=cal, load_line=resistor_line)) == [resistor], "resistor line")
check(graph_data_groups(Document(axes=cal, load_line=LoadLine.constant_current(current_ma=5.0)))
      == [(STR.READOUT_HEADING_LOAD_LINE, [(STR.READOUT_CONSTANT_CURRENT, STR.milliamps(5))])],
      "constant current line")
check(graph_data_groups(Document(axes=cal, limits=limits(power=12.5), load_line=resistor_line))
      == [(STR.READOUT_HEADING_LIMITS, [power]), resistor], "limits, then the load line")

# the operating point last, or the preview while it is being chosen
resistor_line.operating_point_plate_V = 200.0
rows = resistor_line.readout_rows(cal, 200.0)
check(len(rows) == 2 and rows[0][0] == STR.READOUT_Eb and rows[1][0] == STR.READOUT_Ib, "two rows, Vp and Ip")
doc = Document(axes=cal, limits=limits(power=12.5, voltage=250.0, current=60.0), load_line=resistor_line)
check(graph_data_groups(doc) == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, rows)],
      "all groups in the defining order")
preview = resistor_line.readout_rows(cal, 150.0)
check(graph_data_groups(doc, operating_preview=150.0)
      == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, preview)], "the preview replaces the operating point")
resistor_line.operating_point_plate_V = None
check(graph_data_groups(doc, operating_preview=150.0)
      == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, preview)], "the preview shows with no operating point")
check(graph_data_groups(doc) == [all_limits, resistor], "and goes away")
check(graph_data_groups(Document(load_line=resistor_line)) == [resistor], "no axes: the operating point can't be read")

check.finish()
