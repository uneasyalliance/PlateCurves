#
#  test_data_paths.py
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

"""Tests of the default data folders and the short form of paths in saved files (pcg/core/data_paths.py). No Qt."""
import json
import os
import tempfile

from helpers import patched, Checks

import pcg.core.data_paths as dp  # noqa: E402
from pcg.core.aliases import ImagePoint
from pcg.core.graph_type import GraphType
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE, TEMPLATE_FILE

check = Checks()

# ---- the file: the document keeps full paths, the file the short form, both read back the same
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


####################################################################################################
##  FILES AND DOCUMENTS  >  Paths and recent files
####################################################################################################
def test_short_paths_in_files():
    program = os.path.join(dp.APP_DIR, "plate_curve_grapher.py")
    check(os.path.isfile(program), "APP_DIR is the folder of plate_curve_grapher.py")
    app = os.path.realpath(tempfile.mkdtemp())
    with patched(dp, APP_DIR=app):  # (the project's own folder is left alone)
        images, templates, graphs = (os.path.join(app, "data", name) for name in ("images", "templates", "graphs"))
        check(dp._data_folder("image") == images and dp._data_folder("template") == templates
              and dp._data_folder("graph") == graphs, "the three folders are under data in the program's folder")

        # ---- writing: a file directly in its default folder is stored by bare name, anything else in full
        outside = os.path.join(app, "elsewhere", "g.png")
        check(dp.stored_form(os.path.join(images, "g.png"), "image") == "g.png", "in the images folder: bare name")
        check(dp.stored_form(outside, "image") == outside, "outside: full path")
        check(dp.stored_form(os.path.join(images, "deeper", "g.png"), "image") == os.path.join(images, "deeper", "g.png"),
              "a sub-folder of it is outside")
        check(dp.stored_form(os.path.join(templates, "t.pcg_tmpl"), "image") == os.path.join(templates, "t.pcg_tmpl"),
              "the folder must be the one of its kind")
        check(dp.stored_form("", "image") == "" and dp.stored_form("rel.png", "image") == "rel.png", "nothing to change")

        # ---- reading
        check(dp.resolve("g.png", "image") == os.path.join(images, "g.png"), "a bare name is looked up in its folder")
        check(dp.resolve("t.pcg_tmpl", "template") == os.path.join(templates, "t.pcg_tmpl"), "templates too")
        full = os.path.join(app, "x", "g.png")
        check(dp.resolve(full, "image") == full, "a full path is used as it is")
        check(dp.resolve("scans/g.png", "image") == os.path.join(app, "scans", "g.png"), "a relative path is from the program")
        check(dp.resolve(os.path.join("data", "images", "g.png"), "image") == os.path.join(images, "g.png"),
              "a relative path into the data folders")

        # ---- folders
        check(dp.existing_folder("graph") == "", "not there yet: a dialog starts where it likes")
        check(dp.make_folder("graph") == graphs and os.path.isdir(graphs), "made on demand")
        check(dp.existing_folder("graph") == graphs, "now it exists")
        check(dp.make_folder("graph") == graphs, "making it again is fine")
        png = os.path.join(images, "g.png")
        doc = Document(image_path=png, image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal)
        data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
        check(data["image_path"] == "g.png" and "template_path" not in data, "a bare name in the file")
        check(validate_document(data, GRAPH_FILE) == [], "valid")
        back = Document.from_dict(data, GRAPH_FILE, os.path.join(graphs, "a.pcg"))
        check(back.image_path == png, "the full path again in the program")
        doc.image_path = outside
        data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
        check(data["image_path"] == outside, "outside the folders: the full path")
        old = dict(data, image_path="/old/absolute.png")
        check(Document.from_dict(old, GRAPH_FILE, "a.pcg").image_path == "/old/absolute.png", "old files still load")
        rel = dict(data, image_path="scans/g.png")
        check(Document.from_dict(rel, GRAPH_FILE, "a.pcg").image_path == os.path.join(app, "scans", "g.png"),
              "a relative path in a file")
        as_template = Document.from_dict(dict(data, image_path="g.png"), TEMPLATE_FILE, os.path.join(templates, "t.pcg_tmpl"))
        check(as_template.image_path == png, "a template file resolves its image the same way")


test_short_paths_in_files()
check.finish()
