"""Build two ordinary Windows x64 programs from the source-selected graph for the local VM."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_index import TARGET
from windows_compiler import add_arguments, build


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    build(parser.parse_args(), TARGET)
