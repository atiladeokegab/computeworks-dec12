# Vendored browser crypto (pure-JS fallback for web/verify.html)

A page served over plain http from a public address is not a secure context, so `crypto.subtle` is undefined there.
verify.html then checks SHA-256 and Ed25519 with these two files, inlined into the page unmodified
(tests/test_verify_html.py checks the inlined blocks equal these files and that they agree with WebCrypto on a real run).

| File | Package | From | Integrity (npm) | License |
|---|---|---|---|---|
| nacl.min.js | tweetnacl 1.0.3 (`nacl.min.js`) | `npm pack tweetnacl@1.0.3` | sha512-6rt+RN7aOi1nGMyC4Xa5DdYiukl2UWCbcJft7YhxReBGQD7OAM8Pbxw6YMo4r2diNEA8FEmu32YOn9rhaiE5yw== | public domain (Unlicense), LICENSE.tweetnacl |
| sha256.min.js | js-sha256 0.11.0 (`build/sha256.min.js`) | `npm pack js-sha256@0.11.0` | sha512-6xNlKayMZvds9h1Y1VWc0fQHQ82BxTXizWPEtEeGvmOUYpBRy4gbWroHLpzowe6xiQhHpelCQiE7HEdznyBL9Q== | MIT, LICENSE.js-sha256 |
