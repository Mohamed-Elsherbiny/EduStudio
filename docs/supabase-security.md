# Supabase security recommendations for course owners

Review these controls before enrollment opens and after changes to authentication, staffing or hosting. Record the owner, date, staging revision and outcome. Keep secrets and student details out of screenshots, logs and tickets. This checklist changes no settings.

## Protect the administration account

- Enable MFA on your Supabase account. Organization owners should require MFA for all members where available. Confirm recovery access before enforcement.
- Review membership and project permissions each term. Remove former collaborators and limit owner and administrator privileges to people who need them.
- Inventory long-lived API keys, personal access tokens and service-role credentials. Rotate them periodically and replace exposed credentials immediately. Update consumers through a secret store, verify service and revoke old credentials. Check repositories, tickets, chats and logs for accidental disclosures. Keep privileged keys out of student downloads, browsers and course archives.

## Protect students and instructors

- Evaluate [passkeys](https://supabase.com/docs/guides/auth/passkeys) on the staging domain. Client support is experimental. Verify compatibility, enrollment, recovery and an accessible fallback before rollout. Keep a working email path for students on shared devices.
- Add [CAPTCHA](https://supabase.com/docs/guides/auth/auth-captcha) to signup, sign-in and password reset. Check email code requests too. Implement challenge handling and token submission in the client before enabling enforcement. Test expired challenges and accessible retries.
- Offer [MFA](https://supabase.com/docs/guides/auth/auth-mfa) to users. Require a verified second factor for instructors, administrators and other privileged users. Enforce the required assurance level at the service or data boundary for grade changes and exports. Test recovery and factor removal.
- Require verified email for registration unless a documented exception applies. With [passwordless email](https://supabase.com/docs/guides/auth/auth-email-passwordless), verify code delivery and expiry. An authenticated address alone does not grant enrollment or instructor access.
- Enable leaked-password protection where password login is supported and the plan allows it. Check signup and password changes. This control does not protect an OTP-only flow.
- Review [rate limits](https://supabase.com/docs/guides/auth/rate-limits) for login, registration, recovery, email and SMS. Disable unused SMS paths. Monitor provider costs and delivery errors. Rehearse a class of 60 sharing campus Wi-Fi and allow legitimate retries before tightening limits.
- Enable available security notifications for password, email, factor and sign-in method changes. Check [email templates](https://supabase.com/docs/guides/auth/auth-email-templates), delivery and the recovery instructions in each alert.

## Protect course data

- Run Security Advisor and review every finding. Enable row-level security on every table exposed through the Data API. Review grants and policies for reads and writes. Verify guest denial, two students in different courses, a revoked enrollment and instructor access limited to assigned courses. Privileged database connections can bypass RLS, so check server authorization independently.
- Where deployment addresses are stable, restrict database connections to approved networks. Verify both direct and pooled connections and retain an administrative recovery path. Database network restrictions do not replace API policies.

## Roll out safely

Use an isolated staging project and synthetic accounts. Test the actual app, redirects, signup, login, reset, invalid codes, MFA recovery, logout, enrollment and a saved draft after restart. Record any feature that needs client work or a different plan as pending. Change one control at a time, monitor failures and keep a tested rollback route. Never switch production login methods before the compatible client is deployed.

See the [Supabase production checklist](https://supabase.com/docs/guides/security/production-checklist) and [Auth guide](https://supabase.com/docs/guides/auth). Track hosted checks in #11, authorization in #36 and deployment recovery in #17.
