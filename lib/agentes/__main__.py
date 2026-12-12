"""«python3 -I -m agentes»: the same as the «agentes» command. Keep the -I: without it, -m puts the current folder,
often one of the Drive, first on the import path."""

import sys

from .cli import main

sys.exit(main())
