"""CLI entry point for MLWP trait validation."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

import xarray as xr
from loguru import logger

from mlwp_data_specs import __version__
from mlwp_data_specs.api import run_selected_validations
from mlwp_data_specs.specs.reporting import skip_all_checks
from mlwp_data_specs.trait_profiles import Space, StrEnumLike, Time, Uncertainty


def _choice_values(profiles_cls: type[StrEnumLike]) -> list[str]:
    """List sorted trait profile values for CLI `choices`.

    Parameters
    ----------
    profiles_cls : type[StrEnumLike]
        Class listing the supported profiles for a trait axis.

    Returns
    -------
    list[str]
        Sorted profile values.
    """
    return sorted(profiles_cls)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser.

    Returns
    -------
    argparse.ArgumentParser
        Configured parser for trait validation commands.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Validate a dataset against selected trait specs. "
            "At least one of --space/--time/--uncertainty must be provided."
        )
    )
    parser.add_argument("dataset_path", nargs="?", help="Path/URL to dataset (zarr)")
    parser.add_argument(
        "--space", choices=_choice_values(Space), help="Space trait name"
    )
    parser.add_argument("--time", choices=_choice_values(Time), help="Time trait name")
    parser.add_argument(
        "--uncertainty",
        choices=_choice_values(Uncertainty),
        help="Uncertainty trait name",
    )
    parser.add_argument(
        "--s3-endpoint-url",
        default=None,
        help="Optional S3 endpoint URL for opening the dataset",
    )
    parser.add_argument(
        "--s3-anon", action="store_true", help="Use anonymous S3 access"
    )
    parser.add_argument(
        "--print-spec-markdown",
        action="store_true",
        help="Print selected trait specs without running checks",
    )
    parser.add_argument(
        "--list-space", action="store_true", help="List supported space trait values"
    )
    parser.add_argument(
        "--list-time", action="store_true", help="List supported time trait values"
    )
    parser.add_argument(
        "--list-uncertainty",
        action="store_true",
        help="List supported uncertainty trait values",
    )
    return parser


def _print_list(title: str, values: list[str]) -> None:
    """Print a titled list of supported trait values.

    Parameters
    ----------
    title : str
        Section title.
    values : list[str]
        Values to print.
    """
    print(title)
    for value in values:
        print(f"  - {value}")


@logger.catch
def main(argv: Sequence[str] | None = None) -> int:
    """Run trait validation from CLI arguments.

    Parameters
    ----------
    argv : Sequence[str] | None, optional
        Optional argument sequence. Defaults to ``sys.argv`` when omitted.

    Returns
    -------
    int
        Process exit code (``0`` on pass/warn, ``1`` on fail).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_space:
        _print_list("Supported space traits:", _choice_values(Space))
        return 0
    if args.list_time:
        _print_list("Supported time traits:", _choice_values(Time))
        return 0
    if args.list_uncertainty:
        _print_list("Supported uncertainty traits:", _choice_values(Uncertainty))
        return 0

    # values are already validated against the profiles by argparse `choices`
    space = args.space
    time = args.time
    uncertainty = args.uncertainty

    if not any([space, time, uncertainty]):
        parser.error(
            "At least one trait must be selected with --space/--time/--uncertainty"
        )

    if not args.print_spec_markdown and not args.dataset_path:
        parser.error("dataset_path is required unless --print-spec-markdown is used")

    logger.info(f"Running mlwp-data-specs {__version__}")

    if args.print_spec_markdown:
        with skip_all_checks():
            _, specs = run_selected_validations(
                ds=None,
                space=space,
                time=time,
                uncertainty=uncertainty,
            )
        print("\n\n".join(text.strip() for text in specs if text.strip()))
        return 0

    storage_options = {}
    if args.s3_endpoint_url:
        storage_options["endpoint_url"] = args.s3_endpoint_url
    if args.s3_anon:
        storage_options["anon"] = True

    ds = xr.open_zarr(args.dataset_path, storage_options=storage_options or None)
    if storage_options:
        ds.encoding.setdefault("storage_options", storage_options)

    report, _ = run_selected_validations(
        ds=ds,
        space=space,
        time=time,
        uncertainty=uncertainty,
    )
    report.console_print()

    return 1 if report.has_fails() else 0


if __name__ == "__main__":
    raise SystemExit(main())
