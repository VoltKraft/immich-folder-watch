"""Compare private operator working copies with the frozen inventory. Never open evidence references."""
import argparse
import csv
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import operator_followup

COLUMNS = operator_followup.inventory.COLUMNS
FIELDS = COLUMNS[-7:]
PINS = (*operator_followup.PINS,
        '7fbf93642270a88123eee8e3c477cf57a619076fe3297385cea4948e79370594',
        '620cebad188562ec037cc68fc414f6317c0fffd88b73b4eb3483ad3935ac3a46')


def compare(sheets):
    seen = set()
    blanks = dict.fromkeys(FIELDS, 0)
    empty = 0
    for number, (original, pin, working) in enumerate(sheets, 1):
        expected = operator_followup.frozen([(original, pin)])
        if not seen.isdisjoint(expected):
            raise ValueError('Overlapping originals')
        seen.update(expected)
        with working.open(encoding='utf-8-sig', newline='') as stream:
            rows = csv.reader(stream, delimiter='\t', strict=True)
            if next(rows, None) != COLUMNS:
                raise ValueError(f'Sheet {number}: different columns')
            for row in rows:
                location = f'Sheet {number}, line {rows.line_num}'
                if len(row) != len(COLUMNS):
                    raise ValueError(f'{location}: wrong field count')
                old = expected.pop(row[0], None)
                if old is None or row[:-7] != [old[key] for key in COLUMNS[:-7]]:
                    raise ValueError(f'{location}: duplicate, unknown or changed listing')
                refs = row[-7:]
                empty += not any(refs)
                for key, value in zip(FIELDS, refs, strict=True):
                    if value and (not value.isprintable() or value != value.strip() or value[0] in '=+-@'):
                        raise ValueError(f'{location}: invalid {key}')
                    blanks[key] += not value
            if expected:
                raise ValueError(f'Sheet {number}: missing listings')
    return dict(listings=len(seen), withoutReferences=empty, blankFields=blanks,
                accessVerified=False, independentRecipient=False, distributionApproved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'wix', 'supplement', 'fourth', 'fifth'):
        parser.add_argument(name, type=Path, nargs=2, help='Frozen original and working copy')
    parser.add_argument('--later', nargs=3, action='append', metavar=('ORIGINAL', 'SHA256', 'COPY'), default=[])
    args = parser.parse_args()
    pairs = (args.base, args.wix, args.supplement, args.fourth, args.fifth)
    sheets = [(original, pin, working) for (original, working), pin in zip(pairs, PINS, strict=True)]
    sheets.extend((Path(original), pin, Path(working)) for original, pin, working in args.later)
    try:
        report = compare(sheets)
    except (OSError, UnicodeError, csv.Error):
        parser.error('Cannot read private UTF-8 worksheets')
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
