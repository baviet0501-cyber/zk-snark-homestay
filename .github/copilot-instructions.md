# AI Agent Guide — Hotel-Management-System-using-Django

Purpose: Give AI coding agents the minimum, project-specific context to be productive immediately. Focus on how this Django app is structured, how ZK/Merkle/payments tie together, and the non-obvious dev workflows on Windows.

## Architecture Overview
- Framework: Django 3.2 (project `hms_prj`), language default `vi`, DB `sqlite3`.
- Apps: `hotel` (catalog, booking, payments), `booking` (AJAX/selection), `userauths` (ZK auth, Merkle), `user_dashboard` (user area), `addon`.
- URLs:
  - Root routes in `hms_prj/urls.py` include `hotel/`, `booking/`, `user/`, `dashboard/`.
  - Example: `hotel/urls.py` wires index/details, checkout, and payment routes (Stripe/PayPal/VietQR/ZK).
- Templates: Global templates dir via `TEMPLATES['DIRS'] = [BASE_DIR/templates]`. Context processor: `hotel.context_processor.default`.
- Static/Media: `STATICFILES_DIRS = [static]`, `MEDIA_ROOT = media/`. ZK artifacts are in `static/zk_circuits/` (browser) and `zk_circuits/` (backend vkeys).
- Auth: Custom user `AUTH_USER_MODEL = userauths.User`. ZK-only registration/login paths under `user/`.

## ZK + Merkle + Payments — How It Fits
- ZK proof verification is centralized in `userauths.views.verify_zk_proof()` (shells out to `snarkjs groth16 verify`).
  - Windows-aware: prefers `npx snarkjs`, keeps `temp_proof.json` and `temp_signals.json` on failure for debugging.
- Role/Merkle login (`userauths.views.loginViewTemp`):
  - Public signals: `[commitment, roleNumber, merkleRootNumber]`.
  - Validates: commitment == `user.zk_commitment`, roleNumber matches department, merkleRootNumber matches DB Merkle root for that department, and user's `zk_commitment` hash is present in tree leaves.
  - Verification key path (role auth): `zk_circuits/role_auth_verification_key.json` (fallback `auth_verification_key.json`).
- ZK payments (PayPal) in `hotel.views.paypal_create_order_zk`:
  - Verifies proof with `zk_circuits/payment_verification_key.json`.
  - Checks public commitment equals `compute_payment_commitment(booking.total, salt)` where `salt` is derived from `booking_id`.
  - Stores commitment in `hotel.models.PaymentCommitment` then creates PayPal order via REST.
- Merkle support in `userauths/merkle_utils.py`:
  - Simplified SHA256-based leaf and root; maintains `MerkleTree` per department with `root/leaves/emails`.
  - Auto-update on ZK registration; manual endpoints under `user/merkle/*` for view/list/sync/refresh.

## Local Dev — Windows (PowerShell)
- Python setup
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r .\requirments.txt
  python manage.py migrate
  python manage.py runserver
  ```
- Environment variables (read via `environs` in `hms_prj/settings.py`): set `.env` for `STRIPE_PUBLIC_KEY`, `STRIPE_PRIVATE_KEY`, `WEBSITE_ADDRESS`, and Mailgun `MAILGUN_API_KEY`, `MAILGUN_SENDER_DOMAIN`.
- ZK toolchain
  ```powershell
  npm install -g circom snarkjs
  cd .\zk_circuits
  .\compile_payment_commitment.bat
  .\compile_role_auth.bat
  # For password demo (optional): follow SETUP_QUICK.md
  ```
- Files produced and expected:
  - Browser assets copied to `static/zk_circuits/*.wasm` and `*_0001.zkey`.
  - Backend verification keys MUST exist in `zk_circuits/`: `payment_verification_key.json`, `role_auth_verification_key.json` (or `auth_verification_key.json`). Backend reads from project root, not static.
- Sanity test (no proof generation):
  ```powershell
  python .\zk_circuits\test_verify.py
  ```

## Patterns and Conventions
- ZK-first auth: Registration and login accept JSON with `proof` + `publicSignals`; classic password paths are retained but ZK is the intended flow.
- Commitment scheme: `hotel/payment_utils.py` implements field-accurate numeric hash (bn128 prime) for payment commitments. Avoid using string SHA256 for payments; use `compute_payment_commitment()` and `verify_payment_commitment()`.
- Role/department mapping: role string → number with a simple modulo-31 rolling hash. Keep client and server in sync if adding roles.
- Merkle root number: server converts hex `root` → int with `[:10]` slice modulo `2147483647` to match client. Replicate this if adding new checks.
- PayPal: Values are created in configured currency; VND→USD using `PaymentConfig.paypal_vnd_rate` or `settings.VND_TO_USD_RATE`.
- Keys and paths are strict:
  - Payments read vkey from `hms_prj/../zk_circuits/payment_verification_key.json`.
  - Role auth reads `zk_circuits/role_auth_verification_key.json` (fallback `auth_verification_key.json`). Ensure `nPublic` in vkey equals length of `publicSignals`.

## Adding or Changing Features
- New payment proof/circuit:
  - Add Circom in `zk_circuits/`, extend a `*.bat` to compile, export vkey, copy WASM/ZKey to `static/zk_circuits/`, and load vkey from `zk_circuits/` in backend.
  - Verify with `verify_zk_proof()`; keep public signals length consistent with vkey `nPublic`.
- New routes/views:
  - Register under the appropriate app `urls.py` (e.g., `hotel/urls.py`), render via templates under `templates/<app>/`.
  - If calling ZK verify, import `from userauths.views import verify_zk_proof` and pass `proof`, `publicSignals`, and the absolute vkey path.
- Merkle maintenance:
  - Use `userauths.merkle_utils.update_merkle_tree(department)` after bulk user changes; endpoints under `user/merkle/*` provide operational tooling.

## Gotchas
- Missing vkeys are common: backend will 500/400 if `zk_circuits/*_verification_key.json` is absent or malformed.
- On Windows, ensure `npx` is on PATH; `verify_zk_proof` falls back but logs the command used.
- Payment vkey location is NOT under `static/`; keep it in `zk_circuits/` as read by backend (`hotel/views.py`).
- `requirments.txt` spelling is intentional in repo; use that filename.

Key files to read first: `hms_prj/settings.py`, `hms_prj/urls.py`, `hotel/views.py`, `userauths/views.py`, `userauths/merkle_utils.py`, `hotel/payment_utils.py`, `zk_circuits/*.bat`, `zk_circuits/SETUP_QUICK.md`.
