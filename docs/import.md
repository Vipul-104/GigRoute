# Simulated CSV import · Steps 1.5 and 1.6

All six files in data/raw matched their Downloads originals by SHA-256 at
import. Matching files establish copy integrity. They cannot establish how
the original data was generated. No SQLite load or transformation has run.

- Eight companies, seven approved. Pending C006 owns W052 and W061.
  Check its listings during opportunity review before enabling publication.
- All 20 sites reference valid companies. Two sites per area. Approximate
  distances from configured centers exceed the 2 km guideline for W051
  (2.72 km), W052 (2.85), W061 (2.06) and W062 (2.27). Preserve coordinates.
- 500 distinct partner IDs, no blank fields. All coordinates pass broad
  demo bounds. 218 available and 346 consenting are separate totals.
  Parse True and False explicitly. In Python bool("False") evaluates to True
  because the string contains characters. Mask coordinates before downstream
  use when consent is false or unknown. Use a manually selected area instead.
  Companies see aggregate counts only.
- All 500 preferred areas equal home areas. Test preference changes separately
  during recommendation testing. Avoid scoring both columns as independent
  signals. No fuel cost field exists here. Check earnings data before deciding
  on a source for pre-shift estimates. Confirm the earnings expectation basis
  before comparing it to predicted net pay.

The other three files await individual review. Adapt the proposed validation
rules to the actual source headers before Step 1.10. Check processed flags
separately from raw headers and test repeatability of our transformations.
