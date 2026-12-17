"""Time coordinate metadata checks."""

from __future__ import annotations

import xarray as xr

from mlwp_data_specs.checks.coords.names import check_coordinate_attrs
from mlwp_data_specs.specs.reporting import ValidationReport, log_function_call
from mlwp_data_specs.trait_profiles import Time

LEAD_TIME_UNITS = {"s", "seconds", "h", "hours"}


def _is_timedelta(ds: xr.Dataset, coord: str) -> bool:
    """Return whether a coordinate exists and has a ``timedelta64`` dtype.

    Parameters
    ----------
    ds : xr.Dataset
        Dataset being validated.
    coord : str
        Coordinate name.

    Returns
    -------
    bool
        ``True`` if ``coord`` is a coordinate of ``ds`` with dtype kind ``m``.
    """
    return coord in ds.coords and ds.coords[coord].dtype.kind == "m"


@log_function_call
def check_time_coordinate_metadata(ds: xr.Dataset, *, trait: str) -> ValidationReport:
    """Validate coordinate metadata for the selected time trait.

    Parameters
    ----------
    ds : xr.Dataset
        Dataset being validated.
    trait : str
        Selected time profile, one of the `Time` members.

    Returns
    -------
    ValidationReport
        Combined report for all required time coordinates.
    """
    report = ValidationReport()
    section = "Time Coordinate"

    expectations: dict[str, dict[str, set[str]]] = {}
    if trait == Time.OBSERVATION:
        expectations["valid_time"] = {
            "standard_name": {"time"},
        }
    elif trait == Time.FORECAST:
        lead_time_attrs = {"standard_name": {"forecast_period"}}
        # a timedelta64 lead_time carries its unit in the dtype, and xarray keeps
        # its `units` in `encoding`, so only a numeric lead_time needs the attr
        if not _is_timedelta(ds, "lead_time"):
            lead_time_attrs["units"] = LEAD_TIME_UNITS
        expectations.update(
            {
                "reference_time": {
                    "standard_name": {"forecast_reference_time", "time"},
                },
                "lead_time": lead_time_attrs,
            }
        )

    for coord, required_attrs in expectations.items():
        report += check_coordinate_attrs(
            ds,
            section=section,
            requirement=f"Metadata for coordinate '{coord}'",
            coord=coord,
            required_attrs=required_attrs,
        )

    if (
        trait == Time.FORECAST
        and _is_timedelta(ds, "lead_time")
        and "units" in ds.coords["lead_time"].attrs
    ):
        report.add(
            section,
            "No 'units' attribute on a timedelta64 'lead_time'",
            "WARNING",
            "lead_time: has a timedelta64 dtype and a 'units' attribute; xarray "
            "keeps timedelta units in `encoding` and refuses to write the dataset "
            "to zarr/netCDF, so remove 'units' from attrs",
        )

    if "valid_time" in ds.coords and trait == Time.FORECAST:
        report += check_coordinate_attrs(
            ds,
            section=section,
            requirement="Metadata for coordinate 'valid_time'",
            coord="valid_time",
            required_attrs={"standard_name": {"time"}},
        )

    return report
