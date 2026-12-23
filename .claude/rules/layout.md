---
paths:
  - "pcg/**/*.py"
  - "plate_curve_grapher.py"
---
# Layout rules

For production code only; not applied to `tests/`, `tests_qt/`, `qt_stubs.py`. There is **no
formatter: never run `ruff format`** (it cannot do these rules); lay code out by hand and check with `ruff check`.

- The line length limit of 120 characters is soft (E501 is off in `ruff.toml`): break code there, but a comment or a
  message may run over. Find code lines over it with `grep -rnE '^.{121,}' pcg` and judge each.
- When a bracketed list (argument list, list, dict, tuple) is broken over several lines, the closing bracket goes at
  the end of the last line, never alone on its own line. No trailing comma before a closing bracket, except in a
  one-element tuple like `(Dummy,)`.
- A continued line is indented 8 spaces relative to the line containing the opening bracket.
- A list with more than three items (parameter, argument, list, dict, tuple; `self`/`cls` not counted) is always
  one item per line; a three-item list that has to split for any reason is also one item per line.
- A dict literal (key/value pairs) follows the same rules, except that its pairs count as items differently: with
  three or more pairs it is always one pair per line, even if it would fit on one line; with two or fewer it may
  stay on one line if it fits, and if it has to split it is one pair per line. (A `dict(...)` call and a
  comprehension are not literals.)
- A bracketed group of three or fewer items that fits within 120 columns stays on one line; do not break after
  the opening bracket just to put the items on a continuation line.
- A group that has to be split and whose first item can start right after the opening bracket at no more than 8
  columns from the start of the statement (its indentation not counted: `rows = [`, `return {` and `return (` all
  qualify at any indent) does so (`rows = [("a", 1),` / `return (x,`); the other items go on the
  following lines, lined up with the first item (indented 8, or 6 or 7 when the first item starts there; when it
  would start before column 6, pad with as many spaces as needed after the bracket so it starts at 6: `fail( f"..."`).
  Otherwise the break goes right after the opening bracket, but never where the lines after it would start to the
  right of the bracket (as for a call nested on a continuation line, `Leaf(` or `menus=(`): then the first item
  starts right after the bracket and the others line up with it. No line ends in a lone opening bracket of a
  parenthesised or literal group, and no bracket starts a line by itself.
- A group of up to 6 items, each at most 4 characters long (quote characters and spaces count as half a character)
  and without brackets inside, is never split just for its own sake: `QColor(170, 170, 170, 130)`,
  `for m in (1, 2, 5, 10)`.
- Subscripts (`tuple[float, float, float, float]`) are not split by the item count.
- A condition or expression that is too long breaks before `and`, `or` or `|`, the lines at the same indent.
- Ternaries (`a if c else b`) are for choosing between two values of equal weight, on one short line, with a simple
  condition (no `and` / `or`) and nothing with side effects or a long computation in either arm: `sign = -1 if x < 0
  else 1`. Anything else is an `if` / `else`. In particular a `return` that is a guard plus the real value is written
  as the guard first: `if x is None:`, `return None`, a blank line, then `return <the real value>` (not
  `return None if x is None else ...`); a value built over several lines (a `.format(...)` with arguments) is
  assigned in an `if`, not after `else`; and a ternary that makes a call argument too long is an `if` before the call.
  One more case is fine, also as a call argument: a value that is there only when a flag says so, `value if flag
  else None` (`text=f"{v:g}" if labels else None`), as long as it stays on one line.
- Blank lines: two between top-level definitions. Every `return`, `raise`, `continue` and `break` is followed by a blank line
  (after its last line, if it spans several), whatever follows, including the statement after the block it ends, and the end
  of a function (a blank line follows every function, a nested one too). The only exceptions: the end of the file,
  and a next line that continues the statement's chain (`else`, `elif`, `except`, `finally`, `case`; the chain is
  one unit and the blank line goes after all of it). A whole try/except (after its last clause) is followed by a
  blank line too, unless it is at the end of a function. `with` and `match` behave like loops in the rules below.
- An if/elif/else chain (any `if` with an `else` or `elif`) is followed by a blank line, whatever comes next
  (another chain, a plain `if`, a loop, `try`, `return`, an ordinary statement), unless it is the last statement of
  its block. A chain next to another chain, a plain `if`, or a `for`/`while`/`try` has a blank line between them.
  Chains nested inside a branch of another `if` need no blank line before or after (the nesting sets them off).
  The blank-line rules are applied to `pcg/`; existing test scripts are not reformatted for them.
- Nested definitions come first: a function or class defined inside a function is placed right after the docstring,
  before any other statement (never inside an `if` or loop); a class defined inside a class is placed before the
  other members. Each nested definition has a blank line before it, even directly after the docstring. Variables
  the nested functions use are declared after them (they are looked up when the function
  is called). `tests/test_nested_first.py` checks this on `pcg/`.
