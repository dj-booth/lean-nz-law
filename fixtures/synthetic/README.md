# Synthetic fixtures

These XML files are **not** Parliamentary Counsel Office output and they are **not** New Zealand legislation. They use element names from the PCO LENZ guide (September 2015) so the ingest can be tested without an API key.

`legislation.govt.nz` answers HTTP 202 to this environment's automated requests. The fetch client does not try to get past that. Real PCO XML should be ingested later with `NZ_LEGISLATION_API_KEY`, through the API.

The faults in `synth-host-act.xml` are hand-checked. See `tests/golden/expected.json`. Nothing in this directory is a finding about New Zealand law.
