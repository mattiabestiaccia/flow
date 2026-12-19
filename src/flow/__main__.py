import sys

from flow import richiede_python

richiede_python()

from flow.cli import main  # noqa: E402

sys.exit(main())
