import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import happybase
import streamlit as st

from utils.hdfs_client import ServiceUnavailableError

MAX_LONG = 9223372036854775807
THRIFT_HOST = os.environ.get("THRIFT_HOST", "localhost")
THRIFT_PORT = int(os.environ.get("THRIFT_PORT", "9090"))
THRIFT_TIMEOUT_MS = 8000


def parse_row_key(row_key: bytes) -> Tuple[str, int]:
    """Splits <sensorId>_<19-digit-reversedTimestamp> on the LAST underscore."""
    rk_str = row_key.decode("utf-8", errors="replace")
    sensor_id, rev_str = rk_str.rsplit("_", 1)
    epoch_ms = MAX_LONG - int(rev_str)
    return sensor_id, epoch_ms


def _decode_row(row_key: bytes, data: Dict[bytes, bytes]) -> Dict[str, Any]:
    sensor_id, epoch_ms = parse_row_key(row_key)
    ts_iso = datetime.fromtimestamp(epoch_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    def _f(col: bytes) -> float:
        raw = data.get(col)
        return float(raw.decode("utf-8")) if raw is not None else 0.0

    def _s(col: bytes, default: str = "") -> str:
        raw = data.get(col)
        return raw.decode("utf-8", errors="replace") if raw is not None else default

    temp = _f(b"m:temperature")
    hum = _f(b"m:humidity")
    dropout = _s(b"meta:sensor_dropout", "false").lower() == "true" or (temp == 0.0 and hum == 0.0)
    return {
        "row_key": row_key.decode("utf-8", errors="replace"),
        "sensor_id": sensor_id,
        "timestamp_ms": epoch_ms,
        "timestamp_utc": ts_iso,
        "temperature": temp,
        "humidity": hum,
        "gas_ppm": _f(b"m:gas_ppm"),
        "soil_moisture (simulated)": _f(b"m:soil_moisture"),
        "ventilation_status": _s(b"meta:ventilation_status", "UNKNOWN"),
        "anomaly_flag": int(_s(b"meta:anomaly_flag", "0") or 0),
        "zone": _s(b"meta:zone", ""),
        "sensor_dropout": dropout,
        "source": _s(b"meta:source", ""),
    }


def _open_connection() -> happybase.Connection:
    try:
        return happybase.Connection(host=THRIFT_HOST, port=THRIFT_PORT, timeout=THRIFT_TIMEOUT_MS)
    except Exception as exc:
        raise ServiceUnavailableError(f"HBase Thrift server ({THRIFT_HOST}:{THRIFT_PORT}) unreachable: {exc}") from exc


@st.cache_data(ttl=15, show_spinner=False)
def get_table_metadata(table_name: str = "sensor_readings") -> Dict[str, Any]:
    conn = _open_connection()
    try:
        table = conn.table(table_name)
        families = {
            k.decode("utf-8"): {fk.decode("utf-8") if isinstance(fk, bytes) else str(fk): str(fv) for fk, fv in v.items()}
            for k, v in table.families().items()
        }
        regions = []
        for reg in table.regions():
            regions.append(
                {
                    "id": reg.get("id"),
                    "name": reg.get("name", b"").decode("utf-8", errors="replace") if isinstance(reg.get("name"), bytes) else str(reg.get("name", "")),
                    "start_key": reg.get("start_key", b"").decode("utf-8", errors="replace") if isinstance(reg.get("start_key"), bytes) else str(reg.get("start_key", "")),
                    "end_key": reg.get("end_key", b"").decode("utf-8", errors="replace") if isinstance(reg.get("end_key"), bytes) else str(reg.get("end_key", "")),
                    "server": f"{reg.get('server_name', b'').decode('utf-8', errors='replace') if isinstance(reg.get('server_name'), bytes) else reg.get('server_name', '')}:{reg.get('port', '')}",
                }
            )
        return {"families": families, "regions": regions}
    except Exception as exc:
        raise ServiceUnavailableError(f"Failed to read metadata for '{table_name}': {exc}") from exc
    finally:
        conn.close()


@st.cache_data(ttl=15, show_spinner=False)
def get_latest_for_sensors(sensor_ids: List[str], table_name: str = "sensor_readings") -> List[Dict[str, Any]]:
    conn = _open_connection()
    try:
        table = conn.table(table_name)
        results = []
        for sid in sensor_ids:
            prefix = f"{sid}_".encode("utf-8")
            for rk, data in table.scan(row_prefix=prefix, limit=1):
                results.append(_decode_row(rk, data))
        return results
    except Exception as exc:
        raise ServiceUnavailableError(f"HBase latest-reading scan failed: {exc}") from exc
    finally:
        conn.close()


@st.cache_data(ttl=15, show_spinner=False)
def scan_sensor_range(
    sensor_id: str,
    start_ms: int,
    end_ms: int,
    limit: int = 500,
    table_name: str = "sensor_readings",
) -> List[Dict[str, Any]]:
    conn = _open_connection()
    try:
        table = conn.table(table_name)
        row_start = f"{sensor_id}_{MAX_LONG - end_ms:019d}".encode("utf-8")
        row_stop = f"{sensor_id}_{MAX_LONG - start_ms:019d}~".encode("utf-8")
        return [_decode_row(rk, data) for rk, data in table.scan(row_start=row_start, row_stop=row_stop, limit=limit)]
    except Exception as exc:
        raise ServiceUnavailableError(f"HBase range scan failed: {exc}") from exc
    finally:
        conn.close()


@st.cache_data(ttl=15, show_spinner=False)
def scan_filtered(
    filter_expr: str,
    start_ms: int,
    end_ms: int,
    limit: int = 200,
    sensor_id: Optional[str] = None,
    table_name: str = "sensor_readings",
) -> List[Dict[str, Any]]:
    """Bounded filtered scan (always enforces row limit and time window)."""
    conn = _open_connection()
    try:
        table = conn.table(table_name)
        scan_kwargs: Dict[str, Any] = {"filter": filter_expr.encode("utf-8"), "limit": limit}
        if sensor_id:
            scan_kwargs["row_start"] = f"{sensor_id}_{MAX_LONG - end_ms:019d}".encode("utf-8")
            scan_kwargs["row_stop"] = f"{sensor_id}_{MAX_LONG - start_ms:019d}~".encode("utf-8")
        rows = []
        for rk, data in table.scan(**scan_kwargs):
            decoded = _decode_row(rk, data)
            if start_ms <= decoded["timestamp_ms"] <= end_ms:
                rows.append(decoded)
        rows.sort(key=lambda r: r["timestamp_ms"], reverse=True)
        return rows[:limit]
    except Exception as exc:
        raise ServiceUnavailableError(f"HBase filtered scan failed: {exc}") from exc
    finally:
        conn.close()
