"""Datasheets for the tests. The APIs are invented."""

SMALL = """\
# A comment, that must be kept as it is
associated_saas: Pigeon Mail
type: api_first
url: https://pigeon.example/pricing
syntax_version: 0.3
date: 2026-12-01
currency: USD
consumption_units: [requests, emails]
capacity:
  quota_emails_free:
    value: 100
    unit: emails
    period: {value: 1, unit: MONTH}
    window_type: fixed_billing_cycle
max_power:
  rate_requests_free:
    value: 5
    unit: requests
    period: {value: 1, unit: SECOND}
plans:
  free:
    price: 0
    quota: quota_emails_free
    rate: [rate_requests_free]
    endpoints:
      /send:
        workload: {unit: emails, min: 1, max: 10}
      /search:
        alias_polling: {rate: rate_requests_free}
  enterprise:
    price: custom
conflicts: []
"""


def named(name: str) -> str:
    return SMALL.replace("Pigeon Mail", name)
