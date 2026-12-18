# Optional Decoupled Firebase Integration Specification: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Architectural Status: Disabled by Default

The Firebase integration is an **optional, non-authoritative auxiliary adapter**. It is **strictly disabled by default** in all development, testing, and production baselines.

### Mandatory Compliance Guarantees:
1. **Zero Cloud Requirement:** The NudiSetu core engine installs, executes, tests, and qualifies leads with zero Firebase SDK credentials, zero Google Cloud projects, and zero internet connectivity.
2. **PostgreSQL Primacy:** Firebase never functions as a primary data store. No authoritative loan decisions, applicant records, or conversation transcripts originate in Firebase.
3. **Graceful Null-Object Pattern:** If Firebase is disabled or unconfigured, the application instantiates a no-op event publisher (`NullFirebasePublisher`) that discards external dispatch events silently without raising errors, warnings, or logging noise.

---

## 2. Potential Future Use Cases (If Explicitly Enabled)

If enabled by an enterprise deployment with dedicated cloud infrastructure, Firebase may serve two secondary, non-critical roles:

1. **Push Notifications (Firebase Cloud Messaging - FCM):**
   - Alerting mobile loan officers in real time when a new lead enters the `manual_review` or `human_handover` queue.
   - Dispatching silent app-wake signals to field sales agents.
2. **Edge Read-Only Dashboard Sync (Cloud Firestore):**
   - Mirroring non-sensitive, aggregated queue statistics to a distributed client-side dashboard for mobile executives.

---

## 3. Decoupled Architecture: Transactional Outbox Pattern

To prevent network latency or Firebase outages from impacting core voice qualification calls, Firebase synchronization operates strictly asynchronously via an outbox pattern:

```
[Voice Call Completes] ──> [Deterministic Policy Evaluates]
                                    │
                                    ▼
                     [PostgreSQL 16 (Authoritative)]
                     • Save Lead & Decision
                     • Write Outbox Event: 'lead_qualified'
                                    │
                                    ▼ (Async Background Worker)
                     [Outbox Worker Checks Flag]
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
        `ENABLE_FIREBASE=false`           `ENABLE_FIREBASE=true`
                    │                               │
                    ▼                               ▼
            [Discard Event]              [Push to Firebase FCM]
            (Zero Network I/O)           (Outbound Notification)
```

---

## 4. Configuration Schema & Environment Flags

In `.env.example`, Firebase parameters are explicitly designated as disabled:

```ini
# ==========================================
# Optional Decoupled Firebase Integration (DISABLED BY DEFAULT)
# ==========================================
ENABLE_FIREBASE_INTEGRATION=false
FIREBASE_PROJECT_ID=none
FIREBASE_CREDENTIALS_PATH=none
FIREBASE_SYNC_COLLECTIONS=none
```

### Application Initialization Logic
```python
# Conceptual implementation pattern for nudisetu.crm.firebase_adapter
import logging

logger = logging.getLogger(__name__)

class FirebaseAdapter:
    def __init__(self, enabled: bool = False, credentials_path: str = None):
        self.enabled = enabled
        if not self.enabled or not credentials_path or credentials_path == "none":
            self.enabled = False
            logger.info("Firebase integration is disabled. Running on pure PostgreSQL.")
            return

        # Initialization only occurs if explicitly enabled
        self._initialize_sdk(credentials_path)

    async def publish_handover_alert(self, lead_summary: dict):
        if not self.enabled:
            return  # No-op
        # Perform asynchronous notification dispatch
        ...
```
