# process-journey-diagrams Specification

## Purpose

TBD - created by archiving change add-process-journey-diagrams. Update Purpose after archive.

## Requirements

### Requirement: Draft diagrams from one model
The skill SHALL render process, journey and state views from one JSON model into one offline HTML page.

#### Scenario: Valid model renders
- **WHEN** the model is valid and `generate` runs
- **THEN** an index.html is written with all three views and no box overlaps

### Requirement: Fail loudly on bad models
The script SHALL print every problem and write nothing when a check fails.

#### Scenario: Broken model
- **WHEN** a step is unreachable, a decision has one branch, or a state has no exit
- **THEN** each problem is named and the exit code is 1

### Requirement: Spec from approved model
The `spec` command SHALL write one scenario per step and one test per decision branch.

#### Scenario: Spec output
- **WHEN** `spec` runs on a valid model
- **THEN** the markdown has a Given/When/Then per step, a test per branch and a status table
