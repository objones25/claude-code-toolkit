# Service metrics

Read this when a running service needs numbers: request rate, errors, latency, or an alert
that should wake somebody. For one request's story, use logs (`services.md`). For a
training run's curves, use W&B (`wandb.md`).

The Python was run in December 2026 on Python 3.13 with prometheus_client 0.27.0, FastAPI
0.168.1 (the middleware on 0.168.2) and opentelemetry-sdk 1.46.1. The PromQL was **not** run: no Prometheus server was
available, so it follows the Prometheus docs only.

Contents: [What to measure](#what-to-measure) · [Labels](#labels) ·
[Log, metric or trace](#log-metric-or-trace) · [Histograms](#histograms) ·
[Alerting](#alerting) · [Python: prometheus_client](#python-prometheus_client) ·
[Python: OpenTelemetry](#python-opentelemetry) · [Batch jobs](#batch-jobs) · [Sources](#sources)

## What to measure

| Method | Measures | Use it for |
|---|---|---|
| RED | **R**ate of requests, **E**rrors, **D**uration | Each endpoint of a service |
| USE | **U**tilization, **S**aturation, **E**rrors | Each resource: CPU, disk, a connection pool, a queue |
| Four golden signals | Latency, traffic, errors, saturation | RED plus saturation |

Start with RED on every endpoint, because it describes what users get. Add USE for the
resources that can run out.

"Saturation" has two meanings. In USE it is extra work that is waiting, "often queued" [1].
In the SRE book it is how "full" the service is [2], which is closer to what USE calls
utilization. Say which one a dashboard shows.

For each endpoint, record:

- A **counter** of finished requests, with a label for the outcome. Count when the request
  ends, so that errors and durations refer to the same requests.
- A **histogram** of durations, in seconds. Include failed requests: "a slow error is even
  worse than a fast error!" [2]
- A **gauge** of requests in progress, if the service can be overloaded.

An error is whatever the caller would call a failure. That includes exceptions that escape
the handler and a 200 with the wrong content.

## Labels

Every distinct combination of label values is a new time series that the server stores and
indexes. A `user_id` label with 100,000 users makes 100,000 series for each metric, and
for each bucket of a histogram.

Never use as a label: user, request or trace ids, the raw URL path, email addresses, error
messages, or anything else a caller can invent. Put those in the log record.

Keep labels bounded:

- The **route template** (`/items/{item_id}`), never the path (`/items/17`).
- One fixed value, such as `unmatched`, for requests that match no route. Otherwise a
  scanner creates a series for every URL it tries.
- The status class (`5xx`) or the status code.
- The method, with one value such as `_OTHER` for any you do not list: a caller can send
  `ZZZZ1` as a method, and uvicorn with h11 passes it on.
- An enum you control for a reason code.

The Prometheus docs suggest staying below 10 combinations for most metrics, and looking for
another solution above 100 [3]. OpenTelemetry SDKs should cap a metric at 2000 attribute
sets by default and put the rest in one series marked `otel.metric.overflow` [4]. If that
series appears, a label is unbounded.

**Create the series you know will exist.** A counter with labels has no series until its
first `inc()`, so an error rate is missing where you expect 0. Prometheus advises to "export
a default value such as `0`" for those [3]. Calling `REQUESTS.labels("GET", "/items", "5xx")`
at startup is enough.

## Log, metric or trace

| Question | Use |
|---|---|
| How many, how fast, what fraction, since when? | metric |
| What happened to this one request, and why? | log |
| Which of the six services in this request was slow? | trace |
| Should somebody be woken up? | metric |

If you are logging a line in order to count it, use a counter. If you want to add an id as a
label, use a log field.

**Link them with the trace id.** With `opentelemetry-instrumentation-logging`:

```python
LoggingInstrumentor().instrument(inject_trace_context=True)
configure(fmt="json")            # obslog: every record now has otelTraceID and otelSpanID
```

Without `inject_trace_context=True`, version 0.67b1 adds nothing to the record. Leave
`set_logging_format` off, because it installs a logging format of its own.

**Exemplars** attach a trace id to a histogram observation
(`h.observe(0.25, exemplar={"trace_id": tid})`), so a graph can link to an example request.
They only appear in the OpenMetrics format, and Prometheus stores them only with
`--enable-feature=exemplar-storage`. In prometheus_client's multiprocess mode they are
dropped without an error.

## Histograms

**Put your latency target on a bucket boundary.** "What fraction took under 300 ms?" is
exact if 0.3 is a boundary, and an estimate otherwise. prometheus_client's defaults jump
from 0.25 to 0.5.

**You cannot average percentiles.** Two replicas, one with 9500 fast requests and one with
500 slow ones:

```
p99 replica A 0.059s, replica B 2.371s
mean of the two p99s   : 1.215s
true p99 of all 10000  : 2.064s
p99 from merged buckets: 2.132s
```

The mean of the two describes no request. Add the buckets and then take the quantile, as
below. The result is still an estimate, as good as the bucket it falls in is narrow (here 1
to 2.5), so put more boundaries near the numbers you care about.

```promql
histogram_quantile(0.99, sum by (le) (rate(http_server_request_duration_seconds_bucket[5m])))
```

**Averages hide the slow tail.** An average of 100 ms is compatible with 1% of requests
taking 5 seconds [2]. Graph p50 and p99 together.

**OpenTelemetry's default boundaries suit milliseconds** (0, 5, 10, 25 ... 10000). Durations
in seconds nearly all land in the first two buckets. Set them when you create the histogram:

```python
meter.create_histogram("job.duration", unit="s",
                       explicit_bucket_boundaries_advisory=[0.1, 0.3, 1, 5])
```

**Native histograms** choose their own buckets and are stable since Prometheus 3.8.0, but
scraping them still has to be switched on [5]. prometheus_client 0.27.0 cannot produce them.

## Alerting

**Page on symptoms.** "Checkout fails for 2% of users" is a symptom. "CPU is at 90%" is a
possible cause, and often harmless. Alert on what users see, and keep causes on the
dashboard you open afterwards. Page only when somebody has to act now.

**Alert on how fast the error budget burns.** With a target of 99.9% over 30 days, 0.1% of
requests may fail. Burn rate 1 uses that budget in exactly 30 days. The SRE workbook's
starting point for 99.9% [6]:

| Action | Long window | Short window | Burn rate | Budget used |
|---|---|---|---|---|
| Page | 1 hour | 5 minutes | 14.4 | 2% |
| Page | 6 hours | 30 minutes | 6 | 5% |
| Ticket | 3 days | 6 hours | 1 | 10% |

Both windows must be over the threshold. The long one shows that it matters, and the short
one clears the alert soon after the problem ends. For a 99.9% target, the first row is:

```promql
  sum(rate(http_server_requests_total{status_class="5xx"}[1h]))
/ sum(rate(http_server_requests_total[1h])) > 14.4 * 0.001
and
  sum(rate(http_server_requests_total{status_class="5xx"}[5m]))
/ sum(rate(http_server_requests_total[5m])) > 14.4 * 0.001
```

The workbook advises against a `for:` duration as the way to reduce noise: an outage that
comes and goes resets the timer and never fires.

**With little traffic, ratios mislead.** One failure in ten requests is 10%. Alert on a count
over a longer window, or send synthetic requests.

## Python: prometheus_client

```python
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.3, 0.5, 1.0, 2.5, 5.0, 10.0)   # target: 0.3 s
REQUESTS = Counter("http_server_requests_total", "Requests completed.",
                   ["method", "route", "status_class"])
DURATION = Histogram("http_server_request_duration_seconds", "Request duration.",
                     ["method", "route"], buckets=BUCKETS)
IN_FLIGHT = Gauge("http_server_requests_in_flight", "Requests in progress.",
                  multiprocess_mode="livesum")

METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}

class RedMetrics:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = time.perf_counter()
        root = scope.get("root_path", "")
        status = 500                  # an exception that escapes the handler

        async def send_and_note(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        IN_FLIGHT.inc()
        try:
            await self.app(scope, receive, send_and_note)
        except Exception:
            status = 500              # also when a stream breaks after a 200
            raise
        finally:
            IN_FLIGHT.dec()
            method = scope["method"] if scope["method"] in METHODS else "_OTHER"
            matched = scope.get("route")
            mount = scope.get("root_path", "").removeprefix(root)
            route = mount + matched.path if matched is not None else "unmatched"
            REQUESTS.labels(method, route, f"{status // 100}xx").inc()
            DURATION.labels(method, route).observe(time.perf_counter() - started)

app.add_middleware(RedMetrics)
```

The duration runs until the last byte is sent. `@app.middleware("http")` gets control back
when the response *starts*: for a stream that took 0.45 s it recorded 0.00 s, and it counts a
stream that breaks halfway as a success. It also sees `/users/{u}` for a route in a mounted
app, without the mount's prefix.

**Several worker processes need multiprocess mode.** Each worker has its own counters, and a
scrape reaches one worker at random. With three gunicorn workers and 30 requests, six
scrapes of the same counter read `14, 14, 11, 14, 14, 11`. With multiprocess mode they read
`30` every time:

```python
@app.get("/metrics")
def metrics():
    registry = CollectorRegistry()                  # a new one for every scrape
    multiprocess.MultiProcessCollector(registry)
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
```

```python
# gunicorn.conf.py
def child_exit(server, worker):
    multiprocess.mark_process_dead(worker.pid)
```

```bash
export PROMETHEUS_MULTIPROC_DIR=/dev/shm/checkout-metrics     # set by the start script,
rm -rf "$PROMETHEUS_MULTIPROC_DIR"                            # and emptied on every start
mkdir -p "$PROMETHEUS_MULTIPROC_DIR"
```

Several features stop working in this mode, and most do so silently. `Gauge.set_function`
reports 0, `Info` and `Enum` disappear, and so do exemplars and the `process_*` and
`python_*` metrics.

Anyone who can reach `/metrics` can read your routes and traffic. Serve it on an internal
port, or block it at the proxy.

## Python: OpenTelemetry

FastAPI records request metrics through OpenTelemetry by itself (checked on 0.168.1). Set a
provider before the app starts, and write no middleware:

```python
metrics.set_meter_provider(MeterProvider(
    resource=Resource.create({"service.name": "checkout-api", "service.version": "1.4.2"}),
    metric_readers=[PrometheusMetricReader()],
))
app = FastAPI()      # http_server_request_duration_seconds, by method, route and status
```

Don't also record `http.server.request.duration` yourself. The two definitions conflict, and
in the test the series came out with the wrong labels.

`PrometheusMetricReader` has the same several-workers problem and no multiprocess mode.
The usual answer is to push from each worker to a collector over OTLP, which was not tested
here.

## Batch jobs

A job that exits before the next scrape has to leave its numbers somewhere:

```python
registry = CollectorRegistry()          # not the default one
last_success = Gauge("batch_last_success_timestamp_seconds", "Last success.", registry=registry)
last_success.set_to_current_time()      # only after the work succeeded
write_to_textfile("/var/lib/node_exporter/export.prom", registry)   # node_exporter reads it
```

`push_to_gateway("host:9091", job="nightly_export", registry=registry)` is the alternative.
It does not work in multiprocess mode.

Alert on the **age of the last success**, which also catches the job that never started.
Allow at least two full runs before it fires [7]. With OpenTelemetry, call
`provider.shutdown()` at the end so that the last values are exported.

## Sources

Read in December 2026.

1. Brendan Gregg, the USE method. <https://www.brendangregg.com/usemethod.html>
2. Google, *Site Reliability Engineering*, chapter 6.
   <https://sre.google/sre-book/monitoring-distributed-systems/>
3. Prometheus, instrumentation and naming practices.
   <https://prometheus.io/docs/practices/instrumentation/>,
   <https://prometheus.io/docs/practices/naming/>
4. OpenTelemetry metrics SDK specification, "Cardinality limits".
   <https://opentelemetry.io/docs/specs/otel/metrics/sdk/>
5. Prometheus, native histograms specification.
   <https://prometheus.io/docs/specs/native_histograms/>
6. Google, *The Site Reliability Workbook*, chapter 5, "Alerting on SLOs".
   <https://sre.google/workbook/alerting-on-slos/>
7. Prometheus, alerting practices. <https://prometheus.io/docs/practices/alerting/>
8. Grafana's write-up of Tom Wilkie's talk on RED. The original post could not be opened.
   <https://grafana.com/blog/the-red-method-how-to-instrument-your-services/>
9. prometheus_client, multiprocess mode.
   <https://prometheus.github.io/client_python/multiprocess/>
10. FastAPI, OpenTelemetry. <https://fastapi.tiangolo.com/advanced/opentelemetry/>
