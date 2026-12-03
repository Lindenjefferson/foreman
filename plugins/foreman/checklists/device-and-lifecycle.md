# General checklist: device and lifecycle

Slice of `general.md` (its first paragraph says how an item is read and when it applies): the product is installed and runs under a system that suspends, kills or covers it (a phone, a desktop, an embedded unit).

## Device and lifecycle
- **Every screen and background job says what happens when its process dies, comes back from the background or restarts** — the system kills a suspended app and recreates it later, and work that assumed one uninterrupted run is lost, duplicated or shown stale. Verify: the plan lists, per screen and per background job, the state after each interruption; a test or a scripted run kills the process for real (not only a pause), brings it back and checks the state; a retried job is idempotent.
- **A control counts as visible only when it receives the touch with what the system draws on top** — the keyboard, system bars and the largest font scale the project declares cover or push controls that pass at the default size. Verify: the hit test of `web-and-ui.md` runs with the keyboard open where the screen types and at the largest declared font scale.
- **A failure found only on the device gets a test in the fast layer when that layer can see it** — otherwise each regression costs another slow device run. Verify: each fix of a device-only failure adds a fast test that goes red without it, or the task names why only the device sees it and keeps the device run as its proof.
