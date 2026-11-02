"""The visibility session: the panel that replaces the side panel's readout and instructions while it is open (see
visibility_panel.py), the model it edits (visibility_items.py) and how it ends.

The session is live: every click is applied to the document and the graph is redrawn. OK keeps the changes as one
edit (`commit()`, no message: it is a display change). Cancel, Esc, leaving the graph or closing the window, or ending
with nothing different, puts every setting back exactly. The host needs `doc`, `commit(message=)`,
`redraw_overlays()`, `update_menus()`, `side_panel` (where the panel goes) and `view` (to give the keyboard back)."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from ...presentation.visibility_items import VisibilityModel
from ..visibility_panel import VisibilityPanel

if TYPE_CHECKING:
    from ..main_window import MainWindow


class Page(Protocol):
    def dismiss(self) -> None: ...


class VisibilityTool:
    def __init__(
            self,
            host: MainWindow,
            make_panel: Callable[[VisibilityModel, Callable[[], None], Callable[[], None], Callable[[], None]], Page]
            | None = None) -> None:
        self.host = host
        self._make_panel = make_panel or self._qt_panel
        self._panel: Page | None = None
        self._model: VisibilityModel | None = None
        self._original: VisibilityModel | None = None

    def _qt_panel(
            self,
            model: VisibilityModel,
            on_change: Callable[[], None],
            on_ok: Callable[[], None],
            on_cancel: Callable[[], None]) -> Page:
        return VisibilityPanel(
                side=self.host.side_panel,
                view=self.host.view,
                model=model,
                on_change=on_change,
                on_ok=on_ok,
                on_cancel=on_cancel)

    @property
    def active(self) -> bool:
        return self._panel is not None

    def start(self) -> None:
        """Open the panel on the document's settings."""
        if self.active:
            return

        host = self.host
        self._original = VisibilityModel(host.doc)
        self._model = VisibilityModel(host.doc)
        self._panel = self._make_panel(
                self._model,
                self._changed,
                self.accept,
                self.cancel)
        host.update_menus()
        host.redraw_overlays()  # (the readout and the hints give way to the panel)

    def _changed(self) -> None:
        """A box was clicked: the graph shows it at once."""
        if self._model is not None:
            self._model.apply(self.host.doc)
            self.host.redraw_overlays()

    def accept(self) -> None:
        """OK: keep the changes as one edit (none if nothing is different in the end)."""
        self._finish(keep=True)

    def cancel(self) -> None:
        """Cancel (or Esc): everything goes back."""
        self._finish(keep=False)

    def handle_escape(self) -> bool:
        if not self.active:
            return False

        self.cancel()
        return True

    def handle_enter(self) -> bool:
        if not self.active:
            return False

        self.accept()
        return True

    def reset(self) -> None:
        """Leaving the graph or closing the window while the panel is open counts as Cancel (nothing is redrawn)."""
        if not self.active:
            return

        assert self._original is not None
        self._original.apply(self.host.doc)
        self._close()

    def _close(self) -> None:
        panel = self._panel
        self._panel = self._model = self._original = None
        if panel is not None:
            panel.dismiss()

    def _finish(self, keep: bool) -> None:
        model, original = self._model, self._original
        if model is None or original is None:
            return

        self._close()  # (the activity is over before the graph is redrawn)
        host = self.host
        host.view.focus_view()
        if keep and model.states != original.states:
            model.apply(host.doc)
            host.update_menus()
            host.commit()
            return

        original.apply(host.doc)
        host.update_menus()
        host.redraw_overlays()
