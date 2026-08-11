from app_details_bridge.cli import confirm, parser


def test_parser_requires_command() -> None:
    parsed = parser().parse_args(["scan", "--json"])

    assert parsed.command == "scan"
    assert parsed.json


def test_yes_skips_prompt() -> None:
    assert confirm("install", True)
