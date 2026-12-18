# E-Commerce Payment Processing Guide (SampleApp Commerce)

## Transaction flow

Checkout calls `payment-gateway-service` → processor API → webhook confirmation.
A transaction is PENDING_PAYMENT until the webhook confirms settlement.

## Common failure modes

### Processor error code 91 (issuer unavailable)
The card issuer did not respond. The gateway retries twice with exponential
backoff, then surfaces `PaymentGatewayException: charge declined (500)`.
Action: verify gateway connectivity, then retry the transaction manually.

### Invalid gateway credentials
If `GATEWAY_API_KEY` is expired or points to the test environment, every charge
fails immediately with HTTP 500 and no decline code. Check environment
configuration after any deployment.

### Webhook signature mismatch
`WebhookVerificationError` in `payment-gateway-service` means the webhook
signing secret in app configuration differs from the processor dashboard.
Confirmed payments stay PENDING_PAYMENT forever.

## Operational notes

- Order 88123-type stuck orders can be re-synced from the processor dashboard.
- Alert threshold: payment error rate > 2% over 5 minutes.
