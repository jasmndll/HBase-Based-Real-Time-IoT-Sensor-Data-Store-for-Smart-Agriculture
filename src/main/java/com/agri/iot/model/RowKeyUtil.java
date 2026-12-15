package com.agri.iot.model;

/**
 * Utility for building and parsing HBase row keys.
 *
 * <p>Primary (salted) format: {@code <2-digit-salt>_<sensorId>_<19-digit-reversed-timestamp>}
 * <br>Example: {@code 07_S001_9223370300123456789}
 *
 * <p>Why this format?
 * <ul>
 *   <li>Deterministic salt from {@code sensorId} distributes writes evenly across pre-split regions
 *       (preventing hotspotting) while still allowing O(1) prefix lookups for a known sensor.</li>
 *   <li>Reversed timestamp ({@code Long.MAX_VALUE - epochMs}) sorts newest readings first so the
 *       latest reading is always the first row under the sensor's prefix.</li>
 * </ul>
 */
public final class RowKeyUtil {

    public static final int DEFAULT_SALT_BUCKETS = 16;

    private RowKeyUtil() {
    }

    /**
     * Computes deterministic 2-digit salt prefix (00..saltBuckets-1) for a sensorId.
     */
    public static String computeSalt(String sensorId, int saltBuckets) {
        int hash = sensorId.hashCode() & Integer.MAX_VALUE;
        int bucket = hash % saltBuckets;
        return String.format("%02d", bucket);
    }

    /**
     * Formats reversed timestamp as a fixed-width 19-digit zero-padded string.
     */
    public static String reverseTimestamp(long epochMillis) {
        long reversed = Long.MAX_VALUE - epochMillis;
        return String.format("%019d", reversed);
    }

    /**
     * Recovers original epochMillis from a reversed timestamp string.
     */
    public static long unreverseTimestamp(String reversedStr) {
        long reversed = Long.parseLong(reversedStr);
        return Long.MAX_VALUE - reversed;
    }

    /**
     * Builds the salted row key: {@code <salt>_<sensorId>_<reversedTimestamp>}.
     */
    public static String buildSaltedRowKey(String sensorId, long epochMillis, int saltBuckets) {
        return computeSalt(sensorId, saltBuckets) + "_" + sensorId + "_" + reverseTimestamp(epochMillis);
    }

    /**
     * Builds the prefix for scanning all readings of a single sensor (newest first).
     */
    public static String buildSensorPrefix(String sensorId, int saltBuckets) {
        return computeSalt(sensorId, saltBuckets) + "_" + sensorId + "_";
    }

    /**
     * Builds the unsalted row key for Phase 7 benchmark comparisons: {@code <sensorId>_<reversedTimestamp>}.
     */
    public static String buildUnsaltedRowKey(String sensorId, long epochMillis) {
        return sensorId + "_" + reverseTimestamp(epochMillis);
    }

    /**
     * Extracts {@code sensorId} from a salted row key.
     */
    public static String extractSensorId(String saltedRowKey) {
        int firstUnderscore = saltedRowKey.indexOf('_');
        int lastUnderscore = saltedRowKey.lastIndexOf('_');
        if (firstUnderscore < 0 || lastUnderscore <= firstUnderscore) {
            throw new IllegalArgumentException("Invalid salted row key: " + saltedRowKey);
        }
        return saltedRowKey.substring(firstUnderscore + 1, lastUnderscore);
    }

    /**
     * Extracts {@code epochMillis} from either a salted or unsalted row key.
     */
    public static long extractTimestampMs(String rowKey) {
        int lastUnderscore = rowKey.lastIndexOf('_');
        if (lastUnderscore < 0 || lastUnderscore == rowKey.length() - 1) {
            throw new IllegalArgumentException("Invalid row key: " + rowKey);
        }
        return unreverseTimestamp(rowKey.substring(lastUnderscore + 1));
    }
}
