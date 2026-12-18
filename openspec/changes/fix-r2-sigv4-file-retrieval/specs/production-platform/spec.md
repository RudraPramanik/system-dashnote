## ADDED Requirements

### Requirement: R2 presigned downloads use Signature Version 4
When `STORAGE_BACKEND` is `r2`, `presigned_url` for a stored object MUST be a SigV4 GET URL. A browser opening that URL MUST NOT receive `Unauthorized SigV2 authorization is not supported`. The worker MUST still download bytes with `get_storage().download(storage_key)`. `STORAGE_BACKEND=local` MUST keep returning no presigned URL. The URL MUST NOT embed long-lived account secrets beyond the normal presign query.

#### Scenario: Browser can fetch an R2 object
- **GIVEN** a file stored in R2 with a `storage_key`
- **WHEN** the API returns `presigned_url` for that file
- **THEN** the URL MUST use Signature Version 4
- **AND** MUST NOT be a SigV2 query

#### Scenario: Local storage still has no presign
- **GIVEN** `STORAGE_BACKEND=local`
- **WHEN** the API builds a file response
- **THEN** presign MUST stay empty
- **AND** download MUST still be the authenticated API download
