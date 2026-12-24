package com.agri.iot.model;

import com.agri.iot.model.RowKeyUtil.RowKeyMode;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RowKeyUtilTest {

    @Test
    void saltedRowKeyIsDeterministicAndParsesBack() {
        long ts = 1_734_280_000_000L;
        String key1 = RowKeyUtil.buildRowKey("ESP32-S3-ZoneA", ts, RowKeyMode.SALTED, 16);
        String key2 = RowKeyUtil.buildRowKey("ESP32-S3-ZoneA", ts, RowKeyMode.SALTED, 16);

        assertEquals(key1, key2);
        assertEquals("ESP32-S3-ZoneA", RowKeyUtil.extractSensorId(key1, RowKeyMode.SALTED));
        assertEquals(ts, RowKeyUtil.extractTimestampMs(key1));
    }

    @Test
    void unsaltedRowKeyParsesSensorAndTimestamp() {
        long ts = 1_734_280_123_456L;
        String key = RowKeyUtil.buildRowKey("ESP32-S3-ZoneB", ts, RowKeyMode.UNSALTED, 16);

        assertTrue(key.startsWith("ESP32-S3-ZoneB_"));
        assertEquals("ESP32-S3-ZoneB", RowKeyUtil.extractSensorId(key, RowKeyMode.UNSALTED));
        assertEquals(ts, RowKeyUtil.extractTimestampMs(key));
    }

    @Test
    void newerTimestampSortsBeforeOlderTimestampInBothModes() {
        long older = 1_734_280_000_000L;
        long newer = 1_734_280_060_000L;

        for (RowKeyMode mode : RowKeyMode.values()) {
            String olderKey = RowKeyUtil.buildRowKey("ESP32-S3-ZoneA", older, mode, 16);
            String newerKey = RowKeyUtil.buildRowKey("ESP32-S3-ZoneA", newer, mode, 16);
            assertTrue(newerKey.compareTo(olderKey) < 0,
                    "Reversed timestamp must sort newer readings first for mode " + mode);
        }
    }
}
