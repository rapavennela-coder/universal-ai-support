# Universal AI Support — JavaScript/TypeScript SDK

Works in Node 18+ and modern bundlers. Zero dependencies (uses `fetch`).

## Install

Copy `src/index.ts` into your project, or build it:

```bash
npm install && npm run build
```

## Usage

```ts
import { UniSupport } from './src'

const uais = new UniSupport('http://localhost:8000/api/v1', process.env.UAIS_API_KEY!)

const ticket = await uais.investigate({
  problem: 'Payment failing at checkout with a 500 error',
  errorMessage: 'PaymentGatewayException: charge declined',
  priority: 'high',
})

const result = await uais.waitForResult(ticket.investigation_id)
console.log(result.rootCause, result.solutionSteps)
```

See `example.ts` for a complete runnable script (`npm run example`).
