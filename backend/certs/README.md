# Database certificate trust

`supabase-root.crt` is the public **Supabase Root 2021 CA** certificate, not a private key or credential. The Dockerfile installs it into Debian's system certificate store so the pinned LangHost runtime can verify Supabase pooler certificates without disabling TLS verification.

- Download source: https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt
- Supabase guidance: https://supabase.com/docs/guides/platform/ssl-enforcement
- SHA-256 fingerprint of the DER certificate: `807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa`
- Expires: **2031-04-26 10:56:53 UTC**.

Review Supabase's current certificate download and verify the chain before replacing this certificate. The image retains normal public certificate authorities; local plaintext disposable database connections remain unchanged. For Python development outside Docker, supply this public certificate to the client's trust configuration when certificate verification is required.
