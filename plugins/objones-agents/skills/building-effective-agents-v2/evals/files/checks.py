"""Post-deploy checks for the billing service."""

CHECK_NAMES = (
    "config_parses",
    "secrets_present",
    "image_signed",
    "replicas_ready",
    "health_endpoint",
    "readiness_endpoint",
    "tls_certificate",
    "dns_record",
    "load_balancer",
    "log_shipping",
    "metrics_scrape",
    "alert_rules",
    "database_migration",
    "payment_smoke_test",
)


def run_checks(environment: dict) -> list[dict]:
    """One result per check, in the order they run. `environment["broken"]` names what fails."""
    broken = environment.get("broken", set())
    return [{"check": name, "status": "FAILED" if name in broken else "passed"} for name in CHECK_NAMES]
