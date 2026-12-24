package com.agri.iot.model;

/**
 * Utility for building and parsing HBase row keys in both {@code SALTED} and {@code UNSALTED} modes.
 *
 * <ul>
 *   <li>{@code UNSALTED} (default for 3-sensor real replay): {@code <sensorId>_<19-digit-reversedTimestamp>}</li>
 *   <li>{@code SALTED} (for 500–1000+ sensor scale benchmarks): {@code <2-digit-salt>_<sensorId>_<19-digit-reversedTimestamp>}</li>
 * </ul>
 *
 * <p>Note: {@code hash(sensorId) % 16} can collide for a small sensor count (like 3 sensors) and does
 * not spread a single sensor's writes across regions; salting is only beneficial at high sensor cardinality
 * where sequential sensor IDs would otherwise hotspot on a single region.
 */
public final class RowKeyUtil {

    public enum RowKeyMode {
        SALTED,
        UNSALTED
    }

    public static final int DEFAULT_SALT_BUCKETS = 16;

    private RowKeyUtil() {
    }

    public static String computeSalt(String sensorId, int saltBuckets) {
        int hash = sensorId.hashCode() & Integer.MAX_VALUE;
        int bucket = hash % saltBuckets;
        return String.format("%02d", bucket);
    }

    public static String reverseTimestamp(long epochMillis) {
        long reversed = Long.MAX_VALUE - epochMillis;
        return String.format("%019d", reversed);
    }

    public static long unreverseTimestamp(String reversedStr) {
        long reversed = Long.parseLong(reversedStr);
        return Long.MAX_VALUE - reversed;
    }

    public static String buildRowKey(String sensorId, long epochMillis, RowKeyMode mode, int saltBuckets) {
        return mode == RowKeyMode.SALTED
                ? buildSaltedRowKey(sensorId, epochMillis, saltBuckets)
                : buildUnsaltedRowKey(sensorId, epochMillis);
    }

    public static String buildSensorPrefix(String sensorId, RowKeyMode mode, int saltBuckets) {
        return mode == RowKeyMode.SALTED
                ? computeSalt(sensorId, saltBuckets) + "_" + sensorId + "_"
                : sensorId + "_";
    }

    public static String buildSaltedRowKey(String sensorId, long epochMillis, int saltBuckets) {
        return computeSalt(sensorId, saltBuckets) + "_" + sensorId + "_" + reverseTimestamp(epochMillis);
    }

    public static String buildSensorPrefix(String sensorId, int saltBuckets) {
        return computeSalt(sensorId, saltBuckets) + "_" + sensorId + "_";
    }

    public static String buildUnsaltedRowKey(String sensorId, long epochMillis) {
        return sensorId + "_" + reverseTimestamp(epochMillis);
    }

    /**
     * Extracts {@code sensorId} from either a salted ({@code 07_ESP32-S3-ZoneA_<revTs>})
     * or unsalted ({@code ESP32-S3-ZoneA_<revTs>}) row key.
     */
    public static String extractSensorId(String rowKey, RowKeyMode mode) {
        int lastUnderscore = rowKey.lastIndexOf('_');
        if (lastUnderscore <= 0) {
            throw new IllegalArgumentException("Invalid row key: " + rowKey);
        }
        if (mode == RowKeyMode.SALTED) {
            int firstUnderscore = rowKey.indexOf('_');
            if (firstUnderscore < 0 || firstUnderscore >= lastUnderscore) {
                throw new IllegalArgumentException("Invalid salted row key: " + rowKey);
            }
            return rowKey.substring(firstUnderscore + 1, lastUnderscore);
        }
        return rowKey.substring(0, lastUnderscore);
    }

    public static String extractSensorId(String saltedRowKey) {
        return extractSensorId(saltedRowKey, RowKeyMode.SALTED);
    }

    public static long extractTimestampMs(String rowKey) {
        int lastUnderscore = rowKey.lastIndexOf('_');
        if (lastUnderscore < 0 || lastUnderscore == rowKey.length() - 1) {
            throw new IllegalArgumentException("Invalid row key: " + rowKey);
        }
        return unreverseTimestamp(rowKey.substring(lastUnderscore + 1));
    }
}
