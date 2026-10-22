"""
Plate Curve Grapher
===================
Import an image of a device's characteristic graph, calibrate its axes
(Plate Volts on X, Plate milliamps on Y), overlay a maximum-power-dissipation
curve, and save everything as a re-usable template. A DC load line can then be
drawn and saved as a load line graph (.pcg).

States: Empty -> TemplateEdit (graphics file opened) -> LoadLineEdit (draw a load line);
        a template or .pcg file opened from Empty goes straight to LoadLineEdit.
        The "Template" and "Load Line" menus are absent in Empty; "Template" is also
        absent in LoadLineEdit.

Requires:  pip install PySide6
Run:       python plate_curve_grapher.py

Mouse and keyboard: see the Help menu (the text depends on the platform it is run on).

The program is the package in the pcg folder next to this file; this file only starts it.
"""
from pcg.app import main

if __name__ == "__main__":
    main()
