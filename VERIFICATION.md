# Verification log · Hasnain Shariq

Ran `python verify.py` against a new SQLite file. All eight samples were uploaded as multipart files to the Flask extraction route on Python 3.12 with Tesseract 5.5.0. Every fixture explicitly prints USD and formats money with a dollar symbol. Status, totals, warnings, prior-record identity, and multipage count were compared against the fixtures. This is a functional test, not an accuracy benchmark.

| Invoice | Expected and observed | What the clerk should check |
|---|---|---|
| 01 Clean digital PDF | Green; $200; one line | Compare the values against the PDF before recording. |
| 02 Seeded duplicate | Red; existing simulated paid record CHAIRS-220 | Confirm supplier and invoice number in the authoritative payment system. Filename and vendor capitalization do not affect this match. |
| 03 Skewed, low-contrast JPG | Red; OCR read the degraded $200.00 text as $280.00; arithmetic expected $200.00 | Check the digit against the image and hold the invoice. The generator prints $200.00 then adds blur-free skew, low contrast and a local blemish; Tesseract 5 in the test environment misread it. OCR versions may behave differently. |
| 04 Handwritten surcharge PNG | Amber; extracted $200 and flagged a surcharge/adjustment note | The pen-written +5 is visible; it was not treated as a verified numeric change. A coloured-ink heuristic flags possible annotations; it can miss monochrome notes and flag coloured graphics. |
| 05 Multipage PDF | Green; two preview pages and two real item rows, $200 | Page subtotals were not counted as line items. |
| 06 Missing PO PDF | Amber; PO not read because the source has none | Check whether that supplier or process requires a PO. |
| 07 Missing invoice number PDF | Red; invoice number remains empty | Ask the supplier for a proper reference. |
| 08 Rounding JPEG | Amber; $200.02 versus $200.00 within tolerance | Confirm the two-cent difference. |

Additional checks: a fake image and invalid review token were rejected; unchecked or duplicate reviews could not be recorded; a valid review was stored and then blocked as a duplicate. Four simulated historical paid entries plus the newly recorded review persisted. Separate extraction checks confirm that an unreadable currency defaults to USD with a review warning, explicitly labelled CAD is preserved (no conversion), and mixed symbols without an explicit code require review.
