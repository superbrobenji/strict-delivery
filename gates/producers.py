"""Registry of the modules that declare evidence kinds.

Each later gate or tool module defines ``PRODUCES``, a tuple of kind names, and its task appends the
module's dotted name here.
"""

PRODUCER_MODULES: tuple = ("gates.tools.index", "gates.tools.decisions_cli", "gates.tools.findings_cli",
                           "gates.tools.claims_cli", "gates.gate_checkpoint", "gates.tools.program_cli",
                           "gates.gate_context", "gates.gate_evidence", "gates.tools.init")
