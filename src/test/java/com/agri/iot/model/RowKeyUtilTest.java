package com.agri.iot.model;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RowKeyUtilTest {

    @Test
    void saltedRowKeyIsDeterministicAndParsesBack() {
        long ts = 1_734_280_000_000L;
        String key1 = RowKeyUtil.buildSaltedRowKey("S0001", ts, 16);
        String key2 = RowKeyUtil.buildSaltedRowKey("S0001", ts, 16);

        assertEquals(key1, key2);
        assertEquals("S0001", RowKeyUtil.extractSensorId(key1));
        assertEquals(ts, RowKeyUtil.extractTimestampMs(key1));
    }

    @Test
    void newerTimestampSortsBeforeOlderTimestamp() {
        long older = 1_734_280_000_000L;
        long newer = 1_734_280_060_000L;

        String olderKey = RowKeyUtil.buildSaltedRowKey("S0001", older, 16);
        String newerKey = RowKeyUtil.buildSaltedRowKey("S0001", newer, 16);

        assertTrue(newerKey.compareTo(olderKey) < 0,
                "Reversed timestamp must sort newer readings lexicographically before older ones");
    }

    @Test
    void unsaltedRowKeyExtractsTimestamp() {
        long ts = 1_734_280_123_456L;
        String key = RowKeyUtil.buildUnsaltedRowKey("S0042", ts);
        assertTrue(key.startsWith("S0042_"));
        assertEquals(ts, RowKeyUtil.extractTimestampMs(key));
    }
}
