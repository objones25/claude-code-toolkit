# sensor-report

`report(path, client)` reads a CSV export (`sensor,timestamp,value` with a header line) and
returns the mean calibrated reading per sensor. `client.get(sensor)` asks the calibration
service for `{"gain": float, "offset": float}`; the service is sometimes briefly
unreachable (ConnectionError). The report feeds the plant's daily maintenance decisions.
