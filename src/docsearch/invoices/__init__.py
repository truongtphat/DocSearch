"""Reading untrusted e-invoice XML files safely (M13-T03, D-085). Stdlib only, offline.

``xml_safety`` refuses hostile files before parsing; ``xml_reader`` maps a well-formed
e-invoice to ``EInvoice`` as written. Errors carry codes only, never file content.
"""
