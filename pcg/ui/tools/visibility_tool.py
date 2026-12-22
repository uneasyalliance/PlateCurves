#
#  visibility_tool.py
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

"""The visibility session: the popup beside the main window while it is open (see
visibility_popup.py), the model it edits (visibility_items.py) and how it ends.

The session is live: every click is applied to the document and the graph is redrawn. OK keeps the changes as one
edit (`commit()`, no message: it is a display change). Cancel, Esc, leaving the graph or closing the window, or ending
with nothing different, puts every setting back exactly. The host needs `doc`, `commit(message=)`,
`redraw_overlays()`, `update_menus()` and `view` (to give the keyboard back); the popup's parent is the host window."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol


from ...core.aliases import GlobalPoint
from ...presentation.visibility_items import Section, VisibilityModel
from ..visibility_popup import VisibilityPopup

if TYPE_CHECKING:
    from ..main_window import MainWindow


class Page(Protocol):
    def dismiss(self) -> None: ...


class VisibilityTool:
    def __init__(
            self,
            host: MainWindow,
            make_popup: Callable[
                    [VisibilityModel, Callable[[], None], Callable[[], None], Callable[[], None], GlobalPoint | None],
                    Page] | None = None) -> None:
        self._host = host
        self._make_popup = make_popup or self._qt_popup
        self._popup: Page | None = None
        self._model: VisibilityModel | None = None
        self._original: VisibilityModel | None = None

    def _qt_popup(
            self,
            model: VisibilityModel,
            on_change: Callable[[], None],
            on_ok: Callable[[], None],
            on_cancel: Callable[[], None],
            near: GlobalPoint | None) -> Page:
        return VisibilityPopup(
                window=self._host,
                model=model,
                on_change=on_change,
                on_ok=on_ok,
                on_cancel=on_cancel,
                near=near)

    @property
    def active(self) -> bool:
        return self._popup is not None

    def start(self, section: Section | None = None, near: GlobalPoint | None = None) -> None:
        """Open the popup on the document's settings: all of them over the side panel, or (from a right-click menu)
        only `section`, near the screen position `near`."""
        if self.active:
            return

        host = self._host
        self._original = VisibilityModel(host.doc)
        self._model = VisibilityModel(host.doc, section)
        self._popup = self._make_popup(
                self._model,
                self._changed,
                self._accept,
                self._cancel,
                near)
        host.update_menus()
        host.redraw_overlays()

    def _changed(self) -> None:
        """A box was clicked: the graph shows it at once."""
        if self._model is not None:
            self._model.apply(self._host.doc)
            self._host.redraw_overlays()

    def _accept(self) -> None:
        """OK: keep the changes as one edit (none if nothing is different in the end)."""
        self._finish(keep=True)

    def _cancel(self) -> None:
        """Cancel (or Esc): everything goes back."""
        self._finish(keep=False)

    def handle_escape(self) -> bool:
        if not self.active:
            return False

        self._cancel()
        return True

    def handle_enter(self) -> bool:
        if not self.active:
            return False

        self._accept()
        return True

    def reset(self) -> None:
        """Leaving the graph or closing the window while the popup is open counts as Cancel (nothing is redrawn)."""
        if not self.active:
            return

        assert self._original is not None
        self._original.apply(self._host.doc)
        self._close()

    def _close(self) -> None:
        popup = self._popup
        self._popup = self._model = self._original = None
        if popup is not None:
            popup.dismiss()

    def _finish(self, keep: bool) -> None:
        model, original = self._model, self._original
        if model is None or original is None:
            return

        self._close()  # (the activity is over before the graph is redrawn)
        host = self._host
        host.view.focus_view()
        if keep and model.states != original.states:
            model.apply(host.doc)
            host.update_menus()
            host.commit()
            return

        original.apply(host.doc)
        host.update_menus()
        host.redraw_overlays()
