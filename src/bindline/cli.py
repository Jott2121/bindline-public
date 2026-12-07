"""Command-line entry point."""

import argparse
import sys
from collections.abc import Sequence

from bindline import __version__, view
from bindline.cards import measure, sign, validate
from bindline.gate import realized, xlsx
from bindline.gate import run as gate


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = argparse.ArgumentParser(prog="bindline", description=__doc__)
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    commands = parser.add_subparsers(dest="command")
    cards = commands.add_parser("cards", help="Agent Capacity Cards")
    card_commands = cards.add_subparsers(dest="cards_command", required=True)
    validate.add_arguments(
        card_commands.add_parser("validate", help="schema-check cards and report their status")
    )
    measure.add_arguments(
        card_commands.add_parser("measure", help="write a card from a pilot's trial log")
    )
    sign.add_arguments(card_commands.add_parser("sign", help="record who vouches for a card"))
    gate.add_arguments(commands.add_parser("check", help="run the gate on a plan file"))
    xlsx.add_arguments(commands.add_parser("import", help="an Excel export to a plan CSV"))
    realized.add_arguments(
        commands.add_parser("realized", help="claimed against realized savings, from actuals")
    )
    view.add_arguments(commands.add_parser("view", help="a read-only page of a gate run's outputs"))
    args = parser.parse_args(argv)
    if args.version:
        sys.stdout.write(f"bindline {__version__}\n")
        return 0
    commands_run = {
        "cards": lambda: _cards(args),
        "check": lambda: gate.check(args.plan, args.cards, args.rules, args.as_of, args.out),
        "import": lambda: xlsx.run(args.export, args.map, args.out),
        "realized": lambda: realized.run(args.plan, args.actuals, args.task_classes, args.out),
        "view": lambda: view.run(args.folder, args.page),
    }
    handler = commands_run.get(args.command)
    return handler() if handler else 0


def _cards(args: argparse.Namespace) -> int:
    """`bindline cards validate`, `measure` or `sign`."""
    if args.cards_command == "measure":
        return measure.run(args.trials, args.protocol, args.header, args.task_classes, args.out)
    if args.cards_command == "sign":
        return sign.run(args.card, args.signer, args.role, args.at, args.task_classes)
    return validate.run(args.files, args.as_of, args.expect_status, args.task_classes)
