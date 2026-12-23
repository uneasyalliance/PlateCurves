---
paths:
  - "pcg/ui/**/*.py"
---
# UI rules

- Status messages only for file operations and changes to the graph's data; display changes (show / hide, label text,
  place, background, font) call `host.commit()` with no message.
- Menu rule: for any one thing (the DC load line, the AC load line, the grid voltage tangents of each) the menu bar has only an
  Add item while it is absent or a Remove item while it is present, grayed out when it can't be done for other reasons. A thing
  is changed by removing it and adding it again, so there are no replace or edit-in-place commands for them.
