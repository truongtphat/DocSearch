# Realistic tuning contracts (M15-T46)

- Eighteen `real_*` contracts (two per kind: sale, service, works, lease, transport, consulting,
  employment, framework, appendix) and three `real_look_*` look-alikes. All are tuning, and they
  come last in `contract_gen.ALL_FAMILIES`; their names join `NOT_LEARNED_YET`.
- Names, split and feature tags: `contract_real_families.py`. `REAL_TAGS` maps each contract to
  its tags; `tests/unit/testkit/test_contract_real.py` proves each tag is in two or more families.
- Drafts, one module per topic: `contract_real_goods.py` (sale), `contract_real_services.py`,
  `contract_real_frameworks.py`, `contract_real_appendix.py`, `contract_real_works.py`,
  `contract_real_lease.py`, `contract_real_moves.py` (transport), `contract_real_consulting.py`,
  `contract_real_employment.py`, `contract_real_look.py` (look-alikes). Shared blocks: party
  headings and value/payment lines in `contract_real_parts.py`; the closing signature block in
  `contract_real_sign.py`.
- Truth: a role is the descriptive role without the party letter (the letter only when nothing
  else is printed); payment terms are the payment sentence without its label; names and tax codes
  carry no label; a wage is printed but has no field (as in the labour contract). A look-alike has
  no fields.
- Rules checked on the text (`tests/unit/testkit/test_contract_real_rules.py`): every basis,
  licence, authorisation and agreement date is before the signing date; a period start is on or
  after signing and within 60 days; the line after "các bên gồm:" begins a party; every party
  letter used in articles or signatures is introduced in the party block; employment contracts
  print a wage; a signer's name is printed under the line in at least half the contracts and equals
  the representative; a person (the worker) signs with no seal.
- Fixed form (basis lines, national heading, signature lines) is law or habit and is not counted
  as copied text by the sentence-sharing test.
- Each module stays under 300 lines; split by topic when a module grows.
