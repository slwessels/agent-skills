## ADDED Requirements
### Requirement: Journey table keeps words whole
The journey table SHALL give each column a minimum width, SHALL NOT break words mid-word, and SHALL scroll inside its own frame.

#### Scenario: Phone width
- **WHEN** the page is 390px wide
- **THEN** words in table cells stay whole and only the table frame scrolls sideways

### Requirement: Diagram fit toggle
The process and state diagrams SHALL offer "Fit to width" and "Actual size", fit by default on wide screens, with text never below a minimum size.

#### Scenario: Wide flow on desktop
- **WHEN** the page opens at 1280px
- **THEN** the whole diagram is visible at readable size and the toggle switches to actual size
