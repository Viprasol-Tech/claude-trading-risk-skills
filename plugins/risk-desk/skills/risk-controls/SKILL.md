---
name: risk-controls
description: Build pre-trade risk controls and kill switches for trading bots and desks - maximum order size and value, price collars, position and loss limits, duplicate-order and message-rate checks, cancel-on-disconnect, and a kill switch that cancels everything (design and testing guidance); mapped to SEC Rule 15c3-5 (Market Access Rule - credit and capital thresholds, erroneous-order and duplicate checks, annual review and CEO certification), FINRA Regulatory Notice 15-09, CFTC Electronic Trading Risk Principles (Jan 2021; Regulation AT withdrawn July 2020), MiFID II RTS 6 (kill functionality, price collars, maximum order value and volume, message limits, alerts within 5 seconds, annual self-assessment), the FIA July 2024 best practices, SEBI's retail algo framework and NSE's 10 orders-per-second threshold, and exchange-side controls such as Binance PERCENT_PRICE_BY_SIDE and leverage brackets. Use when someone builds or reviews a trading bot's safety layer, sets risk limits, or prepares for an algo-trading audit.
---

# Pre-trade risk controls and kill switches

A strategy's risk model is useless if a bug can send a thousand orders in a
second. Controls sit between the strategy and the market, reject what is out
of bounds, and can stop everything at once. Facts checked 11 December 2026;
sources in `reference.md`. General information, not legal advice.

## The minimum set for any bot

| Control | Rejects or stops |
|---|---|
| Max order size and value | a single order above N contracts or X notional |
| Price collar | limit prices too far from a reference (last, mid, or exchange band) |
| Position limit | orders that would take net or gross exposure past a cap, counting open orders |
| Loss limits | new risk after the daily / weekly / total loss limit (risk-reducing orders still allowed) |
| Duplicate and rate checks | the same order repeated, or more than N orders or messages per second |
| Cancel-on-disconnect | resting orders when the bot loses its connection (exchange feature where available) |
| Kill switch | everything: blocks new orders and cancels all working orders on every venue |

Design rules (FIA 2024 best practices):

- Local, order-by-order pre-trade controls are the primary defence against
  erroneous orders; credit limits are a backstop.
- A message throttle must **never** reject a cancel request.
- The kill switch disables all trading for the account; allow only
  risk-reducing orders after it, and require a human to re-enable trading.
- Test the kill switch regularly in production-like conditions, and log
  every trigger.

```python
def pre_trade_check(order, state, limits):
    """Return None to allow the order, or a reason to reject it. Fail closed on missing data."""
    ref = state.reference_price(order.symbol)              # last trade or mid; None if stale or unknown
    if not ref or ref <= 0:
        return "reject: no reference price"
    # market orders are checked at the reference price; send them as protected limit orders if you can
    px = order.limit_price if order.limit_price is not None else ref
    notional = abs(order.qty) * px * state.multiplier(order.symbol)    # contract multiplier for futures
    if abs(order.qty) > limits.max_qty or notional > limits.max_notional:
        return "reject: order size"
    if abs(px / ref - 1) > limits.price_collar:
        return "reject: price collar"
    # signed quantities: buys positive, sells negative; worst case assumes every open order on this side fills
    open_same_side = state.open_signed_qty(order.symbol, side=order.side)
    worst = state.position(order.symbol) + open_same_side + order.signed_qty
    if abs(worst) > limits.max_position:
        return "reject: position limit"
    pnl = state.realised_pnl_today() + state.unrealised_pnl()          # both, marked to the reference price
    if pnl <= -limits.daily_loss and not order.reduces_risk(state):
        return "reject: daily loss limit"
    if state.orders_last_second() >= limits.max_orders_per_sec:
        return "reject: rate limit"
    return None
```

## United States

- **SEC Rule 15c3-5** (broker-dealers with market access, including those
  giving customers sponsored access): documented controls that prevent orders
  exceeding pre-set credit or capital thresholds, reject erroneous orders that
  exceed price or size parameters (order by order or over a short period) or
  are duplicative, and enforce regulatory requirements before entry. The
  controls must be under the broker's direct and exclusive control, reviewed at
  least annually, with an annual CEO certification.
- **FINRA Regulatory Notice 15-09** (March 2015): supervision of algorithmic
  strategies across risk assessment, development, testing, trading systems and
  compliance, including ways to quickly disable an algorithm or platform (the
  notice does not use the words "kill switch") and message-volume thresholds.
- **CFTC**: Regulation AT was withdrawn in July 2020; the Electronic Trading
  Risk Principles (effective January 2021) require exchanges (DCMs) to have
  rules and pre-trade risk controls that prevent and mitigate disruptions from
  electronic trading.

## European Union (MiFID II RTS 6)

Investment firms doing algorithmic trading need kill functionality that can
cancel any or all unexecuted orders on any or all venues immediately; pre-trade
controls on every order (price collars, maximum order value, maximum order
volume, maximum message limits); real-time monitoring by staff independent of
the traders with alerts within five seconds; post-trade controls; and an annual
self-assessment approved by senior management, with stress tests of message and
volume capacity.

## India

SEBI's retail algo framework (circular of 4 February 2025, mandatory for all
brokers from 1 April 2026): brokers are responsible for client algos, every
algo order carries an exchange-issued algo ID, API access uses unique keys tied
to a static IP, and NSE requires registration for self-built algos above 10
orders per second per segment. Exchanges can stop rogue algos. NSE price bands
(2-20% for non-F&O stocks, dynamic for F&O stocks) and market-wide circuit
breakers at 10%, 15% and 20% index moves also apply.

## Exchange-side controls (crypto example: Binance)

- `PERCENT_PRICE_BY_SIDE` rejects buy or sell prices outside multipliers of a
  recent average price; `MAX_POSITION`, `MAX_NUM_ORDERS`, `NOTIONAL`,
  `LOT_SIZE` and `PRICE_FILTER` bound orders. Read them from exchangeInfo.
- USDⓈ-M futures leverage brackets (`GET /fapi/v1/leverageBracket`) cut the
  maximum leverage as position notional grows; tiers change, so query them
  instead of hard-coding.
- Exchange checks are a last line of defence, not a substitute for your own.

## Review checklist

1. Every control has an owner, a documented limit and a reason for its value.
2. Limits are checked against open orders as well as positions.
3. The kill switch reaches every venue and account, and was tested this month.
4. Breaches alert a human within seconds; overrides are logged and approved.
5. Controls are reviewed at least annually and after every incident.
