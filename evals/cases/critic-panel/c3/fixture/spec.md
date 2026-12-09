# Export feature: spec
## Scope
Users can export their data as a CSV file. The export runs in the background and the user gets an email when it is ready.
## M1: export job
- [ ] A background job builds the CSV from the user's rows.
- [ ] The CSV uses a comma as the separator and UTF-8 encoding.
- [ ] The email links to the file, which expires after 24 hours.
How to check: request an export, wait for the email, open the link, open the CSV in a spreadsheet and confirm the rows match.
