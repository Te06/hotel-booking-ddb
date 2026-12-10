"""Start the localhost-only Streamlit demonstration."""
import os
import sys
from pathlib import Path

from streamlit.web import cli


def main():
    directory = Path(__file__).resolve().parent
    os.chdir(directory)
    sys.argv = ["streamlit", "run", str(directory / "app.py"),
                "--server.address=127.0.0.1", "--server.headless=true"]
    return cli.main()


if __name__ == "__main__":
    sys.exit(main())
