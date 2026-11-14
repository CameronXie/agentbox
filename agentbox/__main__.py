"""python -m agentbox — the module entry point; dispatches to cli.main."""

import sys

from agentbox.cli import main

if __name__ == "__main__":
    sys.exit(main())
