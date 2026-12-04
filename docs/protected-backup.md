# Protected backups (v2.2)

Optional POSIX host tooling, not live storage encryption. No keys or actual Netflix data are supplied. Install in an isolated environment:

    python -m pip install -r requirements-backup.txt

The HTTP application and its container remain dependency-free. This CLI requires POSIX owner permissions, non-symlink regular key/input files and a filesystem supporting hard links. Use separately protected key storage, encrypted staging and encrypted live storage. Do not run on actual organizational data without authorization.

## Example (synthetic workspace only)

Create existing owner-only directories outside the repository. Place staging on encrypted storage and keys separately from backups.

    mkdir -m 700 ~/ros-keys ~/ros-backups ~/ros-staging
    python protected_backup.py keygen ~/ros-keys/first.key
    python protected_backup.py backup researchos.db ~/ros-backups/snapshot.rosenc --key ~/ros-keys/first.key --staging-dir ~/ros-staging
    python protected_backup.py verify ~/ros-backups/snapshot.rosenc --key ~/ros-keys/first.key --staging-dir ~/ros-staging
    python protected_backup.py restore ~/ros-backups/snapshot.rosenc ~/ros-staging/restored.db --key ~/ros-keys/first.key --staging-dir ~/ros-staging

These directories are only permission examples, not encryption configuration. Keygen writes exactly 32 random bytes, mode 0600, without overwriting. Store keys in a separate protected location, with authorized recovery copies. Lost keys mean lost backups. Never put keys, databases, backup files or staging in Git. Restore to a new file; stop the service before choosing the restored database. Preserve workspace binding markers.

## Envelope and verification

ROSBKP01 uses an eight-byte magic marker, a 16-byte truncated SHA-256 identifier of the random key, a random 12-byte nonce, and AES-256-GCM ciphertext with its 16-byte authentication tag. The entire fixed header is authenticated associated data. The identifier is not a secret or proof of identity. The maximum plaintext snapshot is 64 MiB; the CLI processes it in memory. Use a bounded number of backups per key and a documented rotation policy. No password-derived keys or custom cipher implementation.

The source snapshot is created using SQLite online backup and verified before sealing. Verification and restore authenticate the whole envelope first, then check SQLite integrity, foreign keys, expected schema and index coverage. Existing output files are never overwritten. A temporary output is fsynced and linked to a new destination; full power-loss durability is not guaranteed. The encrypted file's size is visible. Authentication does not establish source truth, freshness or protection against rollback to an older valid snapshot.

## Rotate keys

    python protected_backup.py keygen ~/ros-keys/second.key
    python protected_backup.py rotate ~/ros-backups/snapshot.rosenc ~/ros-backups/rotated.rosenc --key ~/ros-keys/first.key --new-key ~/ros-keys/second.key
    python protected_backup.py verify ~/ros-backups/rotated.rosenc --key ~/ros-keys/second.key --staging-dir ~/ros-staging

Rotation authenticates the old envelope and seals the same bytes under the new key in memory. Run verify separately to check SQLite integrity. It never overwrites the old file or revokes existing copies. Keep old keys until authorized retention and recovery requirements allow destruction. No automatic rotation, KMS/HSM, key escrow or remote key storage.

## Boundaries

Live databases, search indexes, standard operations.py backups and exchange exports remain plaintext at application level. The CLI creates plaintext temporary SQLite files in the staging directory and restored plaintext at the selected destination. Normal cleanup is not secure deletion; process crashes, swap, snapshots and forensic recovery can expose data. Use encrypted filesystems, OS access controls and a reviewed backup policy. No direct key ingestion via HTTP, no production deployment, no compliance certification. Dependency versions are not fully locked; review and pin a supported version for enterprise deployment. CI tests synthetic snapshots, not infrastructure or organizational key management.
