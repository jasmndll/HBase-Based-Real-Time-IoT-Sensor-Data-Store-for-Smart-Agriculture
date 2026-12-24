import math
import os
import socket
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit, urlunsplit

import requests
import streamlit as st

NAMENODE_HTTP = os.environ.get("NAMENODE_HTTP", "http://localhost:9870").rstrip("/")
HMASTER_HTTP = os.environ.get("HMASTER_HTTP", "http://localhost:16010").rstrip("/")
WEBHDFS_BASE = f"{NAMENODE_HTTP}/webhdfs/v1"
TIMEOUT_SEC = 5


class ServiceUnavailableError(Exception):
    """Raised when HDFS, HMaster, or Thrift is unreachable."""


def human_bytes(num_bytes: int) -> str:
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{num_bytes} B"


def _get_json(url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT_SEC)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as exc:
        raise ServiceUnavailableError(f"Request to {url} failed: {exc}") from exc


@st.cache_data(ttl=15, show_spinner=False)
def get_cluster_overview() -> Dict[str, Any]:
    """Fetches NameNode /jmx and HMaster /jmx status."""
    nn_status = _get_json(f"{NAMENODE_HTTP}/jmx", {"qry": "Hadoop:service=NameNode,name=NameNodeStatus"})
    fs_ns = _get_json(f"{NAMENODE_HTTP}/jmx", {"qry": "Hadoop:service=NameNode,name=FSNamesystem"})
    fs_state = _get_json(f"{NAMENODE_HTTP}/jmx", {"qry": "Hadoop:service=NameNode,name=FSNamesystemState"})

    nn_bean = nn_status.get("beans", [{}])[0]
    ns_bean = fs_ns.get("beans", [{}])[0]
    state_bean = fs_state.get("beans", [{}])[0]

    hbase_up = False
    hbase_version = "unknown"
    hbase_regions = 0
    hbase_live_rs = 0
    try:
        hb_jmx = _get_json(f"{HMASTER_HTTP}/jmx", {"qry": "Hadoop:service=HBase,name=Master,sub=Server"})
        hb_bean = hb_jmx.get("beans", [{}])[0]
        hbase_up = True
        hbase_live_rs = len(str(hb_bean.get("liveRegionServers", "")).split(";")) if hb_bean.get("liveRegionServers") else 1
        hbase_regions = int(hb_bean.get("numRegionServers", hbase_live_rs))
        hm_assign = _get_json(f"{HMASTER_HTTP}/jmx", {"qry": "Hadoop:service=HBase,name=Master,sub=AssignmentManager"})
        if hm_assign.get("beans"):
            hbase_regions = int(hm_assign["beans"][0].get("ritCount", 0))
    except ServiceUnavailableError:
        try:
            r = requests.get(f"{HMASTER_HTTP}/master-status", timeout=TIMEOUT_SEC)
            hbase_up = r.status_code == 200
        except requests.exceptions.RequestException:
            hbase_up = False

    thrift_up = False
    try:
        with socket.create_connection(("localhost", 9090), timeout=2):
            thrift_up = True
    except OSError:
        thrift_up = False

    return {
        "namenode_state": nn_bean.get("State", "unknown"),
        "namenode_host": nn_bean.get("HostAndPort", "namenode:9000"),
        "capacity_total": int(ns_bean.get("CapacityTotal", 0)),
        "capacity_used": int(ns_bean.get("CapacityUsed", 0)),
        "capacity_remaining": int(ns_bean.get("CapacityRemaining", 0)),
        "files_total": int(ns_bean.get("FilesTotal", 0)),
        "blocks_total": int(ns_bean.get("BlocksTotal", 0)),
        "under_replicated_blocks": int(ns_bean.get("UnderReplicatedBlocks", 0)),
        "missing_blocks": int(ns_bean.get("MissingBlocks", 0)),
        "live_datanodes": int(state_bean.get("NumLiveDataNodes", 0)),
        "dead_datanodes": int(state_bean.get("NumDeadDataNodes", 0)),
        "hbase_up": hbase_up,
        "hbase_live_rs": hbase_live_rs,
        "hbase_rit": hbase_regions,
        "hbase_version": hbase_version,
        "thrift_up": thrift_up,
    }


@st.cache_data(ttl=15, show_spinner=False)
def list_hdfs_dir(path: str) -> List[Dict[str, Any]]:
    """Calls WebHDFS LISTSTATUS on a path like /iot/raw."""
    clean_path = "/" + path.strip("/")
    data = _get_json(f"{WEBHDFS_BASE}{clean_path}", {"op": "LISTSTATUS"})
    statuses = data.get("FileStatuses", {}).get("FileStatus", [])
    rows: List[Dict[str, Any]] = []
    for item in statuses:
        size = int(item.get("length", 0))
        block_size = int(item.get("blockSize", 0))
        is_dir = item.get("type") == "DIRECTORY"
        blocks = 0 if is_dir or size == 0 or block_size == 0 else math.ceil(size / block_size)
        mod_ms = int(item.get("modificationTime", 0))
        mod_str = datetime.fromtimestamp(mod_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") if mod_ms else ""
        rows.append(
            {
                "name": item.get("pathSuffix", ""),
                "path": f"{clean_path}/{item.get('pathSuffix', '')}".replace("//", "/"),
                "type": item.get("type", "FILE"),
                "size_bytes": size,
                "size_human": "-" if is_dir else human_bytes(size),
                "block_size_bytes": block_size,
                "block_size_human": "-" if is_dir else human_bytes(block_size),
                "replication": int(item.get("replication", 0)) if not is_dir else 0,
                "block_count": blocks,
                "modified": mod_str,
            }
        )
    return rows


@st.cache_data(ttl=30, show_spinner=False)
def read_hdfs_text(path: str, max_bytes: int = 16384) -> str:
    """Reads up to max_bytes from a file via WebHDFS OPEN."""
    clean_path = "/" + path.strip("/")
    try:
        resp = requests.get(
            f"{WEBHDFS_BASE}{clean_path}",
            params={"op": "OPEN", "length": max_bytes},
            timeout=TIMEOUT_SEC,
            allow_redirects=False,
        )
        if resp.status_code in (301, 302, 303, 307, 308) and "Location" in resp.headers:
            parts = urlsplit(resp.headers["Location"])
            port = parts.port or 9864
            redirect_url = urlunsplit((parts.scheme, f"localhost:{port}", parts.path, parts.query, parts.fragment))
            resp = requests.get(redirect_url, timeout=TIMEOUT_SEC)
        resp.raise_for_status()
        return resp.text
    except requests.exceptions.RequestException as exc:
        raise ServiceUnavailableError(f"Failed to read {clean_path} via WebHDFS: {exc}") from exc
