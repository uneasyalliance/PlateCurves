"""Tests of the default data folders and the short form of paths in saved files (pcg/data_paths.py). No Qt."""
import json
import os
import tempfile

from helpers import Checks

import pcg.data_paths as dp  # noqa: E402
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.file_validation import validate_document
from pcg.filekinds import GRAPH_FILE, TEMPLATE_FILE

check = Checks()
app = os.path.realpath(tempfile.mkdtemp())
dp.APP_DIR = app  # (the project's own folder is left alone)
images, templates, graphs = (os.path.join(app, "data", name) for name in ("images", "templates", "graphs"))
check(dp.data_folder("image") == images and dp.data_folder("template") == templates
      and dp.data_folder("graph") == graphs, "the three folders are under data in the program's folder")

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

# ---- the file: the document keeps full paths, the file the short form, both read back the same
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
png = os.path.join(images, "g.png")
template = os.path.join(templates, "t.pcg_tmpl")
doc = Document(image_path=png, image_sha256="ab", axes=cal, base_template=template)
data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
check(data["image_path"] == "g.png" and data["template_path"] == "t.pcg_tmpl", "bare names in the file")
check(validate_document(data, GRAPH_FILE) == [], "valid")
back = Document.from_dict(data, GRAPH_FILE, os.path.join(graphs, "a.pcg"))
check(back.image_path == png and back.base_template == template, "full paths again in the program")
doc.image_path = outside
doc.base_template = None
data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
check(data["image_path"] == outside and data["template_path"] is None, "outside the folders: full path; no template")
old = dict(data, image_path="/old/absolute.png")
check(Document.from_dict(old, GRAPH_FILE, "a.pcg").image_path == "/old/absolute.png", "old files still load")
rel = dict(data, image_path="scans/g.png")
check(Document.from_dict(rel, GRAPH_FILE, "a.pcg").image_path == os.path.join(app, "scans", "g.png"),
      "a relative path in a file")
as_template = Document.from_dict(dict(data, image_path="g.png"), TEMPLATE_FILE, os.path.join(templates, "t.pcg_tmpl"))
check(as_template.image_path == png and as_template.base_template == os.path.join(templates, "t.pcg_tmpl"),
      "a template is the template of the graphs made from it")

check.finish()
