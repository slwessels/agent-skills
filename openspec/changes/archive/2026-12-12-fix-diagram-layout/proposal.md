## Why
Supervisor checks on the merged page found three faults. On a phone the journey table is squeezed and words break mid-word. The process diagram opens at the left edge and, on desktop, shows only two steps of a wide flow.

## What Changes
- Journey table: minimum column width, `word-break: normal` and `overflow-wrap: normal` on cells; the table scrolls inside its own frame.
- Process and state diagrams: a "Fit to width" / "Actual size" toggle. Default is fit on desktop. Fit keeps text at least 11px; below that the frame scrolls. Phones default to actual size and scroll inside the frame.
- Tests for minimum cell width and the no mid-word rule, and for the toggle. Example page regenerated.

## How you will check it
1. Open `skills/process-journey-diagrams/example/index.html` on desktop. The process diagram fills the frame width, text readable, all lanes in use.
2. Click "Actual size". The diagram grows and the frame scrolls sideways. Click "Fit to width" to go back.
3. Narrow to phone width (390). Open User journey: words stay whole; the table scrolls sideways inside its frame; the page itself does not.
4. Run `python3 skills/process-journey-diagrams/test_gen_flow.py`. All tests pass.

## Impact
Changes gen_flow.py, its tests and the example page only.
