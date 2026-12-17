"""Tests for time trait validation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from mlwp_data_specs.specs.traits.time_coordinate import Time, validate_dataset


def _observation_ds(valid: bool = True) -> xr.Dataset:
    """Create a minimal observation-style dataset for time trait tests.

    Parameters
    ----------
    valid : bool, optional
        Whether to include required `standard_name` metadata.

    Returns
    -------
    xr.Dataset
        Test dataset instance.
    """
    ds = xr.Dataset(
        coords={
            "valid_time": (
                "valid_time",
                np.array(["2026-01-01T00:00:00"], dtype="datetime64[ns]"),
            )
        }
    )
    if valid:
        ds.coords["valid_time"].attrs["standard_name"] = "time"
    return ds


def test_time_observation_passes() -> None:
    """Observation profile passes when valid_time metadata is compliant."""
    report, _ = validate_dataset(_observation_ds(valid=True), trait=Time.OBSERVATION)
    assert not report.has_fails()


def test_time_observation_fails_without_standard_name() -> None:
    """Observation profile fails when valid_time lacks `standard_name`."""
    report, _ = validate_dataset(_observation_ds(valid=False), trait=Time.OBSERVATION)
    assert report.has_fails()


def _forecast_ds(lead_time: np.ndarray, units: str | None) -> xr.Dataset:
    """Create a minimal forecast-style dataset for time trait tests.

    Parameters
    ----------
    lead_time : np.ndarray
        Lead time values; their dtype decides whether `units` is required.
    units : str | None
        Value of the `units` attribute on `lead_time`, or ``None`` to omit it.

    Returns
    -------
    xr.Dataset
        Test dataset instance.
    """
    ds = xr.Dataset(
        coords={
            "reference_time": (
                "reference_time",
                np.array(["2026-01-01T00:00:00"], dtype="datetime64[ns]"),
                {"standard_name": "forecast_reference_time"},
            ),
            "lead_time": (
                "lead_time",
                lead_time,
                {"standard_name": "forecast_period"},
            ),
        }
    )
    if units is not None:
        ds.coords["lead_time"].attrs["units"] = units
    return ds


TIMEDELTA_LEAD_TIME = np.array([0, 6], "timedelta64[h]").astype("timedelta64[ns]")


@pytest.mark.parametrize(
    ("lead_time", "units", "passes"),
    [
        (TIMEDELTA_LEAD_TIME, None, True),
        (np.array([0, 6]), "hours", True),
        (np.array([0, 6]), None, False),
        (np.array([0, 6]), "days", False),
    ],
)
def test_time_forecast_lead_time_units(
    lead_time: np.ndarray, units: str | None, passes: bool
) -> None:
    """Only a numeric `lead_time` needs `units`; a timedelta64 one does not.

    Parameters
    ----------
    lead_time : np.ndarray
        Lead time values.
    units : str | None
        `units` attribute on `lead_time`, or ``None`` to omit it.
    passes : bool
        Whether validation is expected to pass.
    """
    report, _ = validate_dataset(_forecast_ds(lead_time, units), trait=Time.FORECAST)
    assert report.has_fails() is not passes


def test_time_forecast_timedelta_lead_time_with_units_warns() -> None:
    """A timedelta64 `lead_time` with a `units` attribute warns but doesn't fail."""
    report, _ = validate_dataset(
        _forecast_ds(TIMEDELTA_LEAD_TIME, units="hours"), trait=Time.FORECAST
    )
    assert not report.has_fails()
    assert [r.status for r in report.results if r.status != "PASS"] == ["WARNING"]


def test_time_forecast_timedelta_lead_time_round_trips_through_zarr(
    tmp_path: Path,
) -> None:
    """A timedelta64 `lead_time` can be written to zarr and still passes once read back.

    Parameters
    ----------
    tmp_path : Path
        Pytest temporary directory.
    """
    ds = _forecast_ds(TIMEDELTA_LEAD_TIME, units=None)
    report, _ = validate_dataset(ds, trait=Time.FORECAST)
    assert not report.has_fails()

    path = tmp_path / "forecast.zarr"
    ds.to_zarr(path, mode="w")
    ds_read = xr.open_zarr(path)

    assert "units" not in ds_read.coords["lead_time"].attrs
    report, _ = validate_dataset(ds_read, trait=Time.FORECAST)
    assert not report.has_fails()
