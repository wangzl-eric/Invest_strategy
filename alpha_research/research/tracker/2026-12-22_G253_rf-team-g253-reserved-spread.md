### 2026-12-22 — G253: BAA10Y and GS10 are reserved by name in RES-001 (research lead)
- RES-001 holds US Treasury yields of 1970-1992 for G127's one run. BAA10Y (Baa minus DGS10) and GS10 (the monthly
  DGS10) were not on its list, so the registry check could not see a read of them. Beside the Baa yield, BAA10Y gives
  DGS10 back. Both are now on the list. The credit-hedge session found the gap while working on G245.
- Disclosed: the lead read BAA10Y's monthly means around the 1990-91 recession this morning for G245's brief (the months
  of the low and the high of a spread; no Treasury return, no trend). It is written in the reservation's note.
- No study on main is refused by the change: IDEA-110 and IDEA-111 read BAA10Y from 1993. `study_registry check` OK (83
  studies), `test_reservations.py` 41 passed.
- Files modified: `knowledge/studies/RESERVATIONS.yaml`
- Status: COMPLETE
