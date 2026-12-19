#
#  plate_curve_grapher.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""
Plate Curve Grapher
===================
Import an image of a device's characteristic graph, calibrate its axes
(Plate Volts on X, Plate milliamps on Y), overlay a maximum-power-dissipation
curve, and save everything as a re-usable template. A DC load line can then be
drawn and saved as a load line graph (.pcg).

Modes: Empty -> Template (graphics file opened) -> Load Line (draw a load line);
        a template or .pcg file opened from Empty goes straight to Load Line mode.
        The "Template" and "Load Line" menus are absent in Empty; "Template" is also
        absent in Load Line mode.

Requires:  pip install PySide6
Run:       python plate_curve_grapher.py

Mouse and keyboard: see the Help menu (the text depends on the platform it is run on).

The program is the package in the pcg folder next to this file; this file only starts it.
"""
from pcg.ui.app import main

if __name__ == "__main__":
    main()
