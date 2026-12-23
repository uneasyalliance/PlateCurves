#
#  test_free_labels.py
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

"""Tests of the user's own labels (pcg/core/free_label.py): the data, the file format, the label references, the
commands in the graph mode, and how they are drawn."""
from copy import deepcopy
import json
import types
from dataclasses import replace

from qt_stubs import FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import patched, Checks, label_of

import pcg.ui.graph_labels as graph_labels
from pcg.ui.graph_labels import GraphLabels
from pcg.core.aliases import ImagePoint, ImageVector, ViewportPoint
from pcg.core.graph_type import GraphType
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.display import Background, LabelSettings
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE, TEMPLATE_FILE
from pcg.core.free_label import FreeLabel
from pcg.core.mode_id import ModeId
from pcg.ui.tools.modes import mode_for

check = Checks()
cal = AC(origin_x_px=50, origin_y_px=400, angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300, y1_mA=50)


def make(labels_=()):
    h = types.SimpleNamespace(
        doc=Document(axes=replace(cal, lines_visible=True), free_labels=list(labels_)), committed=[], scene=None,
        view=types.SimpleNamespace(
            set_picking=lambda on, small_cursor=False: None, viewport_point=lambda point: ViewportPoint(*point),
            focus_view=lambda: None, zoom_scale=lambda: 1.0, viewport_point_of_global=lambda pos: ViewportPoint(*pos), scene_point_of_global=lambda pos: ImagePoint(*pos)))
    h.image = FakeImage(450, 450)
    h.graph_labels = GraphLabels(scene=None, host=h)
    h.graph_labels.label_at = lambda pt: h.label_under
    h.label_under = None
    h.redraw_overlays = lambda: None
    h.commit = lambda message=None: h.committed.append(message)
    h.mode = mode_for(ModeId.GRAPH, h)
    return h


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: the user's own
####################################################################################################
def test_data_and_the_file():
    # ---- the data and the file
    moved = LabelSettings(offset=ImageVector(3.0, -4.0), background=Background.OPAQUE)
    one = FreeLabel(text="Class A\nstage", x_px=120.5, y_px=80.0, settings=replace(moved))
    copy = FreeLabel.from_dict(one.to_dict())
    check(copy.to_dict() == one.to_dict(), "a label survives its saved form")
    check(copy != one, "the same text and place, but another label")

    doc = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE,
        axes=deepcopy(cal), free_labels=[one, FreeLabel(text="B", x_px=1.0,
            y_px=2.0)])
    for kind in (GRAPH_FILE, TEMPLATE_FILE):
        data = json.loads(json.dumps(doc.to_dict(kind)))
        check(validate_document(data, kind) == [] and len(data["labels"]) == 2, f"{kind.key}: written, valid")
        again = Document.from_dict(data, kind, "/tmp/a.pcg")
        check([label.to_dict() for label in again.free_labels] == data["labels"], f"{kind.key}: read back")
    bare = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal)
    check("labels" not in bare.to_dict(GRAPH_FILE), "none: not written")

    good = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))

    def problems(**change):
        data = json.loads(json.dumps(good))
        data["labels"] = change["labels"]
        return validate_document(data, GRAPH_FILE)

    check(problems(labels=None) == [], "null is no labels")
    check(problems(labels=[]) == [], "an empty list")
    check(problems(labels="x") == [STR.FILE_LABELS_LIST], "not a list")
    check(problems(labels=[5]) == [STR.FILE_LABEL_OBJECT.format(index=0)], "not an object")
    check(problems(labels=[{"text": "", "x_px": 1, "y_px": 2}]) == [STR.FILE_LABEL_TEXT.format(index=0)], "empty text")
    check(problems(labels=[{"text": 3, "x_px": 1, "y_px": 2}]) == [STR.FILE_LABEL_TEXT.format(index=0)], "text not text")
    check(problems(labels=[{"text": "a", "x_px": 1}]) == [STR.FILE_LABEL_POSITION.format(index=0)], "no y")
    check(problems(labels=[{"text": "a", "x_px": 1, "y_px": float("inf")}]) == [STR.FILE_LABEL_POSITION.format(index=0)],
          "inf")
    check(len(problems(labels=[{"text": "a", "x_px": 1, "y_px": 2, "background": "pink"}])) == 1, "unknown background")
    check(len(problems(labels=[{"text": "a", "x_px": 1, "y_px": 2, "dx_px": "no"}])) >= 1, "dx not a number")

    # ---- its settings, as the drag and the menu hold it
    two = doc.free_labels[1]
    held = two.settings
    check(held is doc._all_label_settings()[-1] and doc._all_label_settings()[-2] is one.settings, "listed with the others")
    held.offset = ImageVector(9.0, 1.0)
    check(doc.free_labels[1].settings.offset.x == 9.0 and doc.free_labels[1].x_px == 1.0, "offset set (a drag)")
    check(one.settings == moved and two is not one, "the other label is as it was")

    # every label gets the same background, the free ones too
    check(doc.set_label_backgrounds(Background.TRANSLUCENT) is True, "changed")
    check(all(label.settings.background is Background.TRANSLUCENT for label in doc.free_labels), "all backgrounds")
    check(doc.set_label_backgrounds(Background.TRANSLUCENT) is False, "already: no change")


def test_commands_of_the_graph_mode():
    # ---- the commands of the graph mode
    answers = []  # the texts the popup answers, in order (None: cancelled)
    asked = []
    with patched(graph_labels, ask_text=lambda parent, title, prompt, text="": asked.append((title, prompt, text)) or answers.pop(0)):

        h = make()
        entries = h.mode.context_menu_entries((200.0, 100.0))
        add = next(e for e in entries if e and e.text == STR.LABEL_ADD)
        names = [e.text for e in entries if e]
        check(names.index(STR.LABEL_ADD) + 1 == names.index(STR.LABELS_ALL_BACKGROUNDS), "Add label is above backgrounds")
        answers[:] = [None]
        add.slot()
        check(not h.doc.free_labels and not h.committed, "a cancelled popup adds nothing")
        answers[:] = ["Plate\nvoltage"]
        add.slot()
        check([label.to_dict() for label in h.doc.free_labels] ==
              [FreeLabel(text="Plate\nvoltage", x_px=200.0, y_px=100.0).to_dict()] and
              h.committed == [None], f"added at the click: {h.doc.free_labels}")
        check(asked[-1] == (STR.LABEL_NAME_FREE, STR.LABEL_TEXT_PROMPT, ""), "the popup")

        h.label_under = label_of(h.doc.free_labels[0].settings, free=h.doc.free_labels[0])
        entries = h.mode.context_menu_entries((200.0, 100.0))
        check([e.text if e else None for e in entries] == [STR.LABEL_EDIT_TEXT, STR.LABEL_REMOVE, STR.LABEL_BACKGROUND,
                                                      STR.LABEL_BORDER],
              f"the label's menu: edit, delete, background, border (no Hide): {[e and e.text for e in entries]}")
        answers[:] = [None]
        entries[0].slot()
        check(h.doc.free_labels[0].text == "Plate\nvoltage" and asked[-1][2] == "Plate\nvoltage", "edit: cancelled")
        answers[:] = ["Plate\nvoltage"]
        entries[0].slot()
        check(h.committed == [None], "edit: the same text is no change")
        answers[:] = ["Anode volts"]
        entries[0].slot()
        check(h.doc.free_labels[0].text == "Anode volts" and h.committed[-1] is None, "edit: changed")
        check(h.doc.free_labels[0].x_px == 200.0 and h.doc.free_labels[0].settings == LabelSettings(), "and it stays where it is")
        entries[2].items[0].slot()
        check(h.doc.free_labels[0].settings.background is Background.OPAQUE, "the background menu")
        entries[1].slot()
        check(h.doc.free_labels == [] and h.committed[-1] is None, "deleted")
        entries[1].slot()
        check(h.doc.free_labels == [], "deleting what is gone does nothing")


def test_the_label_meant_of_two_alike():
    # of two labels that look the same, the one that was meant is removed
    twins = [FreeLabel(text="A", x_px=1.0, y_px=2.0) for _ in range(2)]
    h = make(twins)
    h.graph_labels._delete(twins[1])
    check(len(h.doc.free_labels) == 1 and h.doc.free_labels[0] is twins[0], "the other one stays")


def test_no_axes():
    # no axes: no Add entry (and no label)
    h = make()
    h.doc.axes = None
    check(all(e is None or e.text != STR.LABEL_ADD for e in h.mode.context_menu_entries((200.0, 100.0))), "needs axes")
    h.graph_labels._add((1.0, 2.0))
    check(h.doc.free_labels == [], "and adds nothing")


test_data_and_the_file()
test_commands_of_the_graph_mode()
test_the_label_meant_of_two_alike()
test_no_axes()
check.finish()
