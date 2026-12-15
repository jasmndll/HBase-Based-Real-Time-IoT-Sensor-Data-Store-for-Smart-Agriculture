# Phase 2: HBase Schema Design & Justification

## 1. Table Overview
- **Table Name:** `sensor_readings`
- **Column Families:** `m` (measurements) and `meta` (sensor metadata)

---

## 2. Row Key Design (Time-Series & Hotspotting Prevention)

### Option Comparison
1. **(a) `sensorId + reversedTimestamp`** (e.g., `S001_9223370300123456789`)
   - **Pros:** All readings for a sensor are contiguous in descending time order. Fetching the latest reading is an O(1) prefix scan with `limit = 1`.
   - **Cons:** Sequential sensor IDs (`S001`, `S002`, ...) cluster lexicographically into the same region, causing **region hotspotting** during concurrent writes.
2. **(b) `salt + sensorId + forwardTimestamp`** (e.g., `07_S001_1734280000000`)
   - **Pros:** Hashing the prefix distributes writes evenly across all pre-split regions.
   - **Cons:** Forward timestamps sort oldest-first. Getting the *latest* reading requires either scanning through all historical rows for that sensor or using a slower `Reversed` scan.
3. **Chosen Design (Hybrid): `<2-digit-salt>_<sensorId>_<reversedTimestamp>`**
   - **Format:** `07_S001_9223370300123456789`
   - **`salt`:** `String.format("%02d", Math.abs(sensorId.hashCode()) % 16)` (deterministic bucket `00`–`15`).
   - **`reversedTimestamp`:** `String.format("%019d", Long.MAX_VALUE - epochMillis)`.

### Why This Design Wins
1. **Zero Write Hotspotting:** Hashing `sensorId` into 16 buckets (`00`–`15`) spreads sequential sensor IDs uniformly across 16 pre-split regions.
2. **O(1) Latest-Reading Lookup:** Because `salt` is deterministic from `sensorId` alone, the reader computes `07_S001_` directly—no scatter-gather across 16 buckets—and the very first row returned is the newest reading.
3. **Fast Per-Sensor Range Scans:** A time window `[startMs, endMs]` maps directly to `[07_S001_rev(endMs), 07_S001_rev(startMs)]`, which is a sequential HFile block scan.

---

## 3. Column Family Design
- **`m` (Measurements):** `soil_moisture`, `temperature`, `humidity`
- **`meta` (Metadata):** `field_id`, `location`, `battery`

**Why keep column families to 2?**
In HBase, every column family has its own MemStore and StoreFiles (HFiles). When one MemStore flushes, *all* column families in that region flush—creating small HFiles if families are sparse or numerous. Keeping 2 compact families (separating high-churn telemetry `m` from device context `meta`) follows HBase's golden rule of ≤ 2–3 column families.

---

## 4. Table Properties & Justification

| Property | Value | Justification |
| :--- | :--- | :--- |
| **`TTL`** | `2592000` (30 days) | Raw IoT readings age out automatically during major compactions without expensive `DELETE` scans. |
| **`VERSIONS`** | `1` | Each `(rowKey, column)` represents an immutable point-in-time reading; storing 1 version prevents redundant cell bloat. |
| **`COMPRESSION`** | `'GZ'` *(or `'SNAPPY'`)* | Numeric IoT payloads compress 3–5×. `GZ` works out-of-the-box on every JVM/Hadoop build; `SNAPPY` is recommended in production if native `libsnappy` is linked into HBase for lower CPU overhead. |
| **`DATA_BLOCK_ENCODING`** | `'FAST_DIFF'` | Eliminates repeated row-key prefixes (`07_S001_...`) inside HFile data blocks, cutting block cache RAM and disk usage significantly. |
| **`BLOOMFILTER`** | `'ROW'` | Speeds up point lookups by letting RegionServers skip HFiles that definitely do not contain the target row key. |
| **`SPLITS`** | `01_` through `15_` (16 regions) | Matches our 16 salt buckets so writes are balanced from row #1 without waiting for automatic region splits. |
