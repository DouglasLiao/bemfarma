# Security during development

## Boundaries and authorization

- Identify the actor, untrusted input, resource, and permission before adding an endpoint/command. Deny by default and apply least privilege.
- Authenticate and authorize every protected server read/mutation, including lists, downloads, Server Actions, and user-triggered jobs. A UUID is not access control.
- Scope resources to the authorized user before returning details. Store ownership does not automatically grant pharmacist permissions; assessment is mocked, but roles and permissions must be explicit.
- Allowlist writable serializer/DTO fields. Never treat client-supplied ownership, roles, approval status, final prices, or reserved quantities as authoritative.

## Identity, browser, and transport

- Use maintained authentication/hashing mechanisms. Do not implement custom cryptography or JWT parsers. Validate signatures, allowed algorithms, expiration, and context claims required by the contract.
- Define session/refresh-token expiration, rotation, and revocation for the chosen flow. Do not store session tokens in localStorage by default; prefer sessions/BFF with HttpOnly, Secure, and appropriate SameSite cookies.
- Cookie authentication requires CSRF protection on mutations. Use explicit CORS origins; CORS does not replace authentication or CSRF protection. Define trusted proxies before trusting proxy headers.
- Use TLS in published environments. Rate-limit login, uploads, and sensitive endpoints; avoid account enumeration through unnecessarily different responses.
- Preserve React escaping. External HTML requires an explicit need and appropriate sanitization; avoid dangerouslySetInnerHTML. Validate a compatible CSP rather than adding a permissive global exception.

## Personal data and files

- CPF, addresses, and prescriptions are sensitive project data. Use synthetic fixtures and minimize collection, API exposure, retention, and inclusion in logs, traces, analytics, and errors.
- Keep secrets out of code, images, examples, bundles, and ConfigMaps. Never put credentials in NEXT_PUBLIC_. Use appropriate secret management; base64-encoded Kubernetes Secrets are not safe to commit merely because they are encoded.
- Prescription uploads must validate authorization, size, allowed extensions, file contents/signatures, and server-generated names. Client-provided MIME types are insufficient. Apply proxy-layer limits appropriate to the environment too.
- Store uploads privately, without execution, outside the public web root. Authorize downloads; signed URLs, when used, expire quickly. Do not automatically open attachments or expose active previews of untrusted content.
- Document simulated validation limits. Assess quarantine/content scanning before real processing; do not describe mocks as implemented protection.

## Database, integrations, and payments

- Use the ORM/parameterized SQL. Never concatenate input into SQL, shell commands, paths, or templates. Validate external URL destinations and restrict internal-network access when accepting user URLs.
- Set gateway timeouts and verify webhook origin/authenticity according to the provider. Browser redirects do not confirm payment.
- Apply idempotency and reconciliation to payments, refunds, and inventory; confirm financial effects only through authenticated sources.
- Do not expose PostgreSQL/Redis to browsers or the public internet. Separate permissions and credentials by role/environment; disable debug in published environments.
- Use compatible dependency/image versions, lockfiles, and an update process. Review advisories and address demonstrated risk; a clean scan does not certify security.

## Evidence and review

- Test with synthetic identities/data: another user's objects, unauthorized fields, invalid uploads, webhook replay, and financial concurrency.
- Do not test against production, real prescriptions, or third-party accounts. Do not call a missing best practice a confirmed vulnerability without establishing a boundary violation and impact.
- For security changes, record the control, validation evidence, and limitations. Do not run a full security audit as a side effect of ordinary implementation.

## References

- [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP file uploads](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [Next.js data security](https://nextjs.org/docs/app/guides/data-security)
