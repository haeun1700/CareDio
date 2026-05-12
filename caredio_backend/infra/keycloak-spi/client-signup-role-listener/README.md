# Client Signup Role Listener

Keycloak Event Listener SPI that assigns only safe initial roles after user registration.

## Confirmed Project Values

| Item | Value |
|---|---|
| Provider id | `client-signup-role-listener` |
| Keycloak image | `quay.io/keycloak/keycloak:24.0` |
| Android client_id | `oceansbio-android` |
| Windows client_id | `oceansbio-windows` |
| Patient role | `patient` |
| Doctor pending role | `pending_doctor` |

## Signup Policy

| Signup client | Assigned role | Attributes |
|---|---|---|
| `oceansbio-android` | `patient` | `signup_client=oceansbio-android`, `approval_status=approved_patient` |
| `oceansbio-windows` | `pending_doctor` | `signup_client=oceansbio-windows`, `approval_status=pending_doctor` |
| unknown | none | none |

`doctor` is never assigned by this provider. A Keycloak administrator must manually approve a pending doctor by removing `pending_doctor` and granting `doctor`.

Missing realm, user, or role data is logged and does not block signup.

The current sanitized realm export in this repository does not include `pending_doctor`.
Before enabling this listener, confirm that the target Keycloak realm has the `pending_doctor` realm role.

## Build

```bash
cd caredio_backend/infra/keycloak-spi/client-signup-role-listener
mvn clean package
```

Expected output:

```text
target/client-signup-role-listener-1.0.0.jar
```

## Docker Build

```bash
cd caredio_backend/infra/keycloak-spi/client-signup-role-listener
docker build -t oceansbio-keycloak:24.0-signup-role-listener .
```

Use the resulting image instead of `quay.io/keycloak/keycloak:24.0`, or copy the built jar to `/opt/keycloak/providers/` and run:

```bash
/opt/keycloak/bin/kc.sh build
```

The existing compose file is not changed automatically. Update the `keycloak` service image after the custom image has been built.

## Enable Listener

In Keycloak Admin Console:

1. Open `Realm Settings`.
2. Open `Events`.
3. Add `client-signup-role-listener` to `Event listeners`.
4. Save.

## Manual Test Scenarios

1. Android client signup
   - Expected: `patient` role is assigned.
2. Windows client signup
   - Expected: `pending_doctor` role is assigned.
   - Expected: `doctor` role is not assigned.
3. Unknown client signup
   - Expected: no automatic role assignment.
4. Admin approval for pending doctor
   - Remove `pending_doctor`.
   - Manually grant `doctor`.
5. Backend login after approval
   - Backend should treat only `doctor` as doctor authority.
   - Doctor DB auto-mapping remains a separate backend task.
