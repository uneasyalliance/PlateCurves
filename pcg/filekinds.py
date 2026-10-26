"""File kinds: everything that differs between the kinds of file the program opens / saves."""
from dataclasses import dataclass

from . import text
from .mode_id import ModeId

# Fields every saved file must contain. All the other fields a file can hold have a default
# (the value in a fresh Document), which is used when the file leaves them out.
REQUIRED_KEYS = (
        "format",
        "version",
        "image_path",
        "image_sha256")


@dataclass(frozen=True)
class FileKind:
    key: str  # short id ("image", "template", "graph"): the key in Document.file_paths
    name: str  # the word for this kind of file in messages
    description: str  # used when a file of another kind is opened: "a template"
    ext: str  # default file extension ("" for images)
    file_filter: str  # file dialog filter (the open dialog adds "All files")
    format: str  # value of the "format" field inside the file ("" for images)
    open_title: str  # menu item text and open dialog title
    shortcut: str  # keyboard shortcut of the open menu item
    save_title: str  # save dialog title ("" for images, which are never saved)
    open_mode: ModeId  # mode entered after opening a file of this kind
    has_load_line: bool = False  # also stores the template path and the DC load line

    @property
    def open_filter(self) -> str:
        return self.file_filter + ";;" + text.FILTER_ALL_FILES

    @property
    def required_keys(self) -> tuple[str, ...]:
        """The fields a saved file of this kind must contain."""
        return REQUIRED_KEYS


IMAGE_FILE = FileKind(
        key="image",
        name=text.KIND_IMAGE_NAME,
        description=text.KIND_IMAGE_DESCRIPTION,
        ext="",
        file_filter=text.KIND_IMAGE_FILTER,
        format="",
        open_title=text.KIND_IMAGE_OPEN,
        shortcut="Ctrl+I",
        save_title="",
        open_mode=ModeId.TEMPLATE)
TEMPLATE_FILE = FileKind(
        key="template",
        name=text.KIND_TEMPLATE_NAME,
        description=text.KIND_TEMPLATE_DESCRIPTION,
        ext=".pcg_tmpl",
        file_filter=text.KIND_TEMPLATE_FILTER,
        format="plate-graph-template",
        open_title=text.KIND_TEMPLATE_OPEN,
        shortcut="Ctrl+L",
        save_title=text.KIND_TEMPLATE_SAVE,
        open_mode=ModeId.LOAD_LINE)
GRAPH_FILE = FileKind(
        key="graph",
        name=text.KIND_GRAPH_NAME,
        description=text.KIND_GRAPH_DESCRIPTION,
        ext=".pcg",
        file_filter=text.KIND_GRAPH_FILTER,
        format="plate-curve-graph",
        open_title=text.KIND_GRAPH_OPEN,
        shortcut="Ctrl+O",
        save_title=text.KIND_GRAPH_SAVE,
        open_mode=ModeId.LOAD_LINE,
        has_load_line=True)
OPEN_KINDS = (IMAGE_FILE, TEMPLATE_FILE, GRAPH_FILE)  # order of the File menu items
SAVED_KINDS = (TEMPLATE_FILE, GRAPH_FILE)  # kinds that we save (they have a "format")


def kind_for_path(path: str) -> FileKind:
    """Which kind of file this is, going by its extension (anything else is an image)."""
    low = path.lower()
    for kind in SAVED_KINDS:
        if low.endswith(kind.ext):
            return kind

    return IMAGE_FILE
