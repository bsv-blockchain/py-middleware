# CHANGELOG

All notable changes to this project will be documented in this file. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Table of Contents

- [2.1.0 - 2026-12-15](#210---2026-12-15)
- [2.0.3 - 2026-05-20](#203---2026-05-20)
- [2.0.2 - 2026-01-20](#202---2026-01-20)

---

## [2.1.0] - 2026-12-15

### Security

- Require `bsv-sdk>=2.5.0` (#83, #91). bsv-sdk 2.3.2 through 2.4.0 can crash (segfault)
  in the C extension when parsing a transaction with a crafted script length
  ([GHSA-49jm-v8w3-4j8c](https://github.com/bsv-blockchain/py-sdk/security/advisories/GHSA-49jm-v8w3-4j8c)).

### Fixed

- Payments from TS/Go clients (`AuthFetch`), which send the `x-bsv-payment` transaction as
  base64 AtomicBEEF, are now accepted (#97):
  - `PySdkBridge.internalize_action` decodes base64 AtomicBEEF with the new
    `parse_atomic_payment()` helper, calls `wallet.internalize_action(args, originator)`, and
    reports the real txid and the satoshis of output 0. Hex-encoded raw transactions are no
    longer accepted.
  - The example payment middleware (`examples/django_example`) issues and verifies the
    derivation prefix with the wallet nonce (`create_nonce` / `verify_nonce`) instead of a
    format check, requires output 0 to cover the price, passes TS-shaped
    `InternalizeActionArgs`, and rejects results that are not newly accepted.

### Changed

- Relicensed from MIT to the Apache License 2.0; added `NOTICE` and `PATENTS` (#89, #90).
  Package metadata uses the SPDX license expression `Apache-2.0`.
- Allow Django 5.x: the requirement is now `django>=3.2.0,<6.0.0` (#82).
- Added Python 3.14 support (#98). On Python 3.14, `django>=5.2.8` is required (the first
  Django release that supports 3.14).
- CI: updated GitHub Actions versions (#77–#81, #84–#88, #94–#96).

### Notes

- Supported Python versions: 3.10, 3.11, 3.12, 3.13, 3.14

---

## [2.0.3] - 2026-05-20

### Changed

- Added Python 3.13 support (tested and verified)
- Updated dependency to require `bsv-sdk>=2.1.3` (fixes Python 3.13 compatibility)
- Added Python 3.12 and 3.13 to CI test matrix
- Added Dependabot configuration for automated dependency updates

### Notes

- Supported Python versions: 3.10, 3.11, 3.12, 3.13
- The `--pre` flag is no longer required for installation

---

## [2.0.2] - 2026-01-20

> **⚠️ Beta Quality Release**
> 
> This release implements BRC-100 compliance and is considered **beta quality**.
> While the version number is `2.0.1`, this is the first release with the new authentication
> architecture and may contain bugs. Please report any issues.
> 
> This version requires `bsv-sdk>=2.0.0b1`.
> 
> **Installation:**
> 
> ```bash
> pip install bsv-middleware --pre
> ```
> The `--pre` flag is required because this package depends on `bsv-sdk>=2.0.0b1` (beta).

### Added

- Django middleware implementing BRC-103 Peer-to-Peer Mutual Authentication
- BRC-104 HTTP Transport support for authentication messages
- Certificate handling with request, receive, and verification capabilities
- Selective disclosure support for certificate fields
- AuthMiddleware class for seamless Django integration
- Support for `.well-known/auth` endpoint
- Cryptographic handshake between server and external wallet/user
- Comprehensive test suite with Django test integration

### Changed

- Updated dependency to require `bsv-sdk>=2.0.0` for BRC-100 compliance
- JSON wire formats now use camelCase for cross-SDK compatibility with TypeScript and Go SDKs

### Notes

- This release ensures cross-SDK interoperability with TypeScript SDK and Go SDK(v2.0.0+)
- Compatible with wallet-toolboxs v2.0.0+
- Requires Django 3.2+ and Python 3.8+

---

