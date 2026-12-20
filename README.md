# Plate Curve Grapher

Plate Curve Grapher is a tool for working with scans of load lines of vacuum
tubes on a computer as if you were drawing load lines on paper. You import an
image of the graph from a data sheet, calibrate the axes, and define limits. You
may draw DC and AC load-lines, set an operating point, and mark grid voltage
curve tangents to allow calculations.

Graphs with load-lines may be saved to files, and template files may also be
saved to allow re-use of graphs with some of the electrical data defined.

## Requirements

Python 3.10 or newer, with PySide6 (QT 6) for graphics. PySide6 is the only
dependency not part of the standard python install. Install the library via pip:
`python -m pip install PySide6`. If you use another alias for python (such as
`py` or `python3`) use that for the pip install. Plate Curve Grapher should run
on any system where those requirements can be met.

## Running the program

From the project folder, start it with:

    python plate_curve_grapher.py

After that, you may load a graph image from a data sheet scan, or load a
previously saved graph template or graph from previous work. See the Help menu
for further instructions.

## Help

See the help menu in the application for more information.

## Testing

From the project folder, run `python tests/run_all.py` and `python tests_qt/test_real_qt.py`.

## License

GPL v3. See [LICENSE](LICENSE).

