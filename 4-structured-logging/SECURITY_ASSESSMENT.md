# Local security assessment

- **Authentication and authorization:** The earlier lab had no login or role
  enforcement. The application now uses Argon2 hashes and 30-minute HS256 JWTs;
  active users and their current roles are checked in SQLite on every request.
  Admins can read and write, viewers can only read. Health, login and local
  documentation are public.
- **Validation:** Pydantic checks device type, status, IPv4 and nonblank names
  and IDs. Validation responses omit submitted input. SQLAlchemy constructs
  parameterized queries. Device creation still has a possible concurrency race:
  two simultaneous requests for the same ID can result in a database error
  rather than the documented 409.
- **Browser and errors:** React escapes rendered values and does not use raw
  HTML. Tokens are held in memory only. Unexpected errors return a generic
  response. Security headers deny framing and MIME sniffing. CORS allows only
  the two local Vite origins.
- **Secrets and logging:** Local credentials, signing key and database backups
  are ignored by Git. Request logs omit bodies and query strings; run Uvicorn
  with `--no-access-log`. Do not log or capture tokens or passwords.
- **Requires review for deployment:** This is local HTTP development software,
  not a production security configuration. It lacks HTTPS, MFA, token
  revocation, refresh tokens, password reset and production rate limiting.
  Admin/viewer login, role controls, logout and refresh were checked in a local
  browser using an isolated temporary database. Verify them again with your
  own local accounts; responsive and full interactive workflows still need
  manual review.
