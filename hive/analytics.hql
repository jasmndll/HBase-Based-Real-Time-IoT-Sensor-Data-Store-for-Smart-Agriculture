-- Phase 5: Hive External Tables & Batch Analytics over HDFS (/iot/staging)

CREATE EXTERNAL TABLE IF NOT EXISTS iot_poultry_50k (
  event_ts_ms BIGINT,
  event_date STRING,
  ts_raw STRING,
  sensor_id STRING,
  zone STRING,
  temperature DOUBLE,
  humidity DOUBLE,
  gas_ppm DOUBLE,
  soil_moisture DOUBLE,
  ventilation_status STRING,
  anomaly_flag INT,
  sensor_dropout STRING,
  source STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
STORED AS TEXTFILE
LOCATION '/iot/staging/poultry_50k_hive';

CREATE EXTERNAL TABLE IF NOT EXISTS iot_synthetic_1m (
  event_ts_ms BIGINT,
  event_date STRING,
  ts_raw STRING,
  sensor_id STRING,
  zone STRING,
  temperature DOUBLE,
  humidity DOUBLE,
  gas_ppm DOUBLE,
  soil_moisture DOUBLE,
  ventilation_status STRING,
  anomaly_flag INT,
  sensor_dropout STRING,
  source STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
STORED AS TEXTFILE
LOCATION '/iot/staging/synthetic_1m_hive';

-- 1. Daily averages per sensor (excluding sensor_dropout = 'true') -> /iot/analytics/hive_daily_avg_50k
INSERT OVERWRITE DIRECTORY '/iot/analytics/hive_daily_avg_50k'
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
SELECT
  sensor_id,
  event_date,
  COUNT(*) AS valid_readings,
  ROUND(AVG(temperature), 2) AS avg_temp_c,
  ROUND(AVG(humidity), 2) AS avg_humidity_pct,
  ROUND(AVG(gas_ppm), 2) AS avg_gas_ppm
FROM iot_poultry_50k
WHERE sensor_dropout = 'false'
GROUP BY sensor_id, event_date
ORDER BY sensor_id, event_date;

-- 2. Anomaly & dropout counts per sensor -> /iot/analytics/hive_anomalies_50k
INSERT OVERWRITE DIRECTORY '/iot/analytics/hive_anomalies_50k'
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
SELECT
  sensor_id,
  COUNT(*) AS total_readings,
  SUM(anomaly_flag) AS total_anomalies,
  SUM(CASE WHEN sensor_dropout = 'true' THEN 1 ELSE 0 END) AS sensor_dropouts
FROM iot_poultry_50k
GROUP BY sensor_id
ORDER BY sensor_id;

-- 3. Ventilation-OFF duration per sensor (estimated: assumes uniform 5-minute interval per reading) -> /iot/analytics/hive_vent_off_50k
INSERT OVERWRITE DIRECTORY '/iot/analytics/hive_vent_off_50k'
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
SELECT
  sensor_id,
  COUNT(*) AS vent_off_readings,
  COUNT(*) * 5 AS vent_off_minutes,
  ROUND((COUNT(*) * 5) / 60.0, 2) AS vent_off_hours
FROM iot_poultry_50k
WHERE ventilation_status = 'OFF'
GROUP BY sensor_id
ORDER BY sensor_id;

-- 4. Gas threshold events (gas_ppm > 250.0; catches 844 of 1,678 non-dropout spike anomalies; normal max is 232.42 ppm) -> /iot/analytics/hive_gas_events_50k
INSERT OVERWRITE DIRECTORY '/iot/analytics/hive_gas_events_50k'
ROW FORMAT DELIMITED FIELDS TERMINATED BY '\t'
SELECT
  sensor_id,
  COUNT(*) AS gas_above_250_count,
  ROUND(MAX(gas_ppm), 2) AS max_gas_ppm
FROM iot_poultry_50k
WHERE gas_ppm > 250.0
GROUP BY sensor_id
ORDER BY sensor_id;
